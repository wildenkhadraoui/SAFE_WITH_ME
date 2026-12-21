"""High-level SAFE_WITH_ME local AI orchestration service with persistence and audit logs."""

from __future__ import annotations

import re
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.ai import AIConversation, AIMessage
from app.models.detection import MitreTechnique
from app.models.foundation import AuditLog
from app.services.ai.context_builder import (
    build_alert_context,
    build_event_context,
    build_incident_context,
    build_platform_overview_context,
    build_risk_context,
    sanitize_text,
)
from app.services.ai.ollama_client import (
    OllamaClient,
    OllamaError,
    OllamaHealth,
)
from app.services.ai.prompt_templates import (
    build_alert_analysis_messages,
    build_chat_messages,
    build_event_explanation_messages,
    build_incident_summary_messages,
    build_risk_explanation_messages,
)
from app.services.ai.response_validator import (
    StructuredAIResponse,
    build_graceful_fallback_response,
    parse_and_validate_ai_response,
)

_MITRE_ID_RE = re.compile(r"\bT\d{4}(?:\.\d{3})?\b")


def validate_emitted_mitre_ids(db: Session, text: str) -> tuple[list[str], list[str]]:
    """Compare MITRE IDs emitted by an LLM against the verified local catalog."""
    emitted = sorted(set(_MITRE_ID_RE.findall(text or "")))
    if not emitted:
        return [], []
    verified = set(db.scalars(select(MitreTechnique.technique_id)).all())
    valid = [m for m in emitted if m in verified]
    unverified = [m for m in emitted if m not in verified]
    return valid, unverified


def _summarize_evidence_bullets(ctx: dict[str, Any] | None) -> list[str]:
    if not ctx:
        return ["No database record context was attached to this request."]
    bullets: list[str] = []
    origin = ctx.get("data_origin")
    if origin:
        bullets.append(
            f"Data origin: {origin} (synthetic={bool(ctx.get('is_synthetic', False))})"
        )
    rtype = ctx.get("record_type")
    if rtype == "platform_overview":
        counts = ctx.get("counts", {})
        bullets.append(
            f"Database counts: {counts.get('total_events', 0)} events "
            f"({counts.get('real_events', 0)} real, {counts.get('synthetic_events', 0)} synthetic), "
            f"{counts.get('total_alerts', 0)} alerts, "
            f"{counts.get('total_correlated_incidents', 0)} correlated incidents, "
            f"{counts.get('total_local_iocs', 0)} local IOCs."
        )
    elif rtype == "security_event":
        bullets.extend(
            [
                f"Event ID: {ctx.get('event_id')} | Source: {ctx.get('source_system')} | Severity: {ctx.get('severity')}",
                f"Host: {ctx.get('hostname') or 'unknown'} | Src IP: {ctx.get('source_ip') or 'n/a'} | Dest IP: {ctx.get('destination_ip') or 'n/a'}",
                f"Timestamp: {ctx.get('timestamp_utc')} | Category: {ctx.get('event_category')}",
            ]
        )
    elif rtype == "alert":
        bullets.extend(
            [
                f"Alert: {ctx.get('title')} ({ctx.get('severity')}, risk={ctx.get('risk_score')}/100)",
                f"Rule: {ctx.get('rule', {}).get('rule_key')} | Supporting events: {ctx.get('event_count')}",
                f"Host: {ctx.get('hostname') or 'unknown'} | Source IP: {ctx.get('source_ip') or 'n/a'}",
            ]
        )
    elif rtype == "correlated_incident":
        bullets.extend(
            [
                f"Incident: {ctx.get('title')} ({ctx.get('severity')}, risk={ctx.get('risk_score')}/100)",
                f"Hosts: {', '.join(ctx.get('affected_hosts') or []) or 'n/a'} | IPs: {', '.join(ctx.get('related_ips') or []) or 'n/a'}",
                f"Correlation reason: {ctx.get('correlation_reason')}",
            ]
        )
    elif rtype == "risk_breakdown":
        bd = ctx.get("risk_breakdown") or {}
        bullets.append(
            f"Target: {ctx.get('target_type')} '{ctx.get('title')}' | Score: {ctx.get('risk_score')}/100 ({bd.get('risk_tier', 'unknown')})"
        )
        for k, v in (bd.get("contributions") or {}).items():
            bullets.append(f"Factor contribution — {k}: +{v}")
    if ctx.get("prompt_injection_warning"):
        bullets.append(f"SECURITY NOTICE: {ctx['prompt_injection_warning']}")
    return bullets


class AIService:
    """Coordinating service for all local AI operations in SAFE_WITH_ME."""

    def __init__(
        self,
        *,
        settings: Settings | None = None,
        client: OllamaClient | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.client = client or OllamaClient.from_settings(self.settings)

    def get_health(self) -> OllamaHealth:
        return self.client.check_health(ai_enabled=self.settings.ai_enabled)

    def _get_or_create_conversation(
        self,
        db: Session,
        *,
        conversation_id: str | None,
        title: str,
        context_type: str,
        context_id: str | None,
    ) -> AIConversation:
        if conversation_id:
            existing = db.scalar(
                select(AIConversation).where(AIConversation.id == conversation_id)
            )
            if existing is not None:
                return existing
        conv = AIConversation(
            title=sanitize_text(title, 180) or "SOC Assistant Session",
            context_type=context_type,
            context_id=context_id,
            model_name=self.client.model_name,
        )
        db.add(conv)
        db.flush()
        return conv

    def _run_and_persist(
        self,
        db: Session,
        *,
        action: str,
        conversation_id: str | None,
        title: str,
        context_type: str,
        context_id: str | None,
        user_prompt_display: str,
        messages: list[dict[str, str]],
        evidence_ctx: dict[str, Any] | None,
        citations: list[dict[str, Any]] | None = None,
        knowledge_injection_warnings: list[str] | None = None,
        actor: str = "soc_analyst",
    ) -> dict[str, Any]:
        conv = self._get_or_create_conversation(
            db,
            conversation_id=conversation_id,
            title=title,
            context_type=context_type,
            context_id=context_id,
        )

        db.add(
            AIMessage(
                conversation_id=conv.id,
                role="user",
                content=sanitize_text(user_prompt_display, 2000),
            )
        )
        db.flush()

        evidence_bullets = _summarize_evidence_bullets(evidence_ctx)
        fallback_used = False
        parsed_json = False
        latency_ms: float | None = None
        model_used = self.client.model_name
        structured: StructuredAIResponse

        if not self.settings.ai_enabled:
            fallback_used = True
            structured = build_graceful_fallback_response(
                reason="AI_ENABLED is set to false",
                evidence_summary=evidence_bullets,
            )
        else:
            try:
                gen = self.client.chat(messages, format_json=True)
                latency_ms = gen.latency_ms
                model_used = gen.model
                structured, parsed_json = parse_and_validate_ai_response(
                    gen.content,
                    fallback_evidence=evidence_bullets,
                )
            except OllamaError as exc:
                fallback_used = True
                structured = build_graceful_fallback_response(
                    reason=str(exc),
                    evidence_summary=evidence_bullets,
                )

        # Ensure observed evidence always includes server-verified prompt-injection warning if present.
        if evidence_ctx and evidence_ctx.get("prompt_injection_warning"):
            warn = f"SECURITY NOTICE: {evidence_ctx['prompt_injection_warning']}"
            if warn not in structured.observed_evidence:
                structured.observed_evidence.insert(0, warn)

        # Surface prompt-injection warnings detected inside retrieved RAG documents.
        if knowledge_injection_warnings:
            for kw in knowledge_injection_warnings:
                msg = f"SECURITY NOTICE (RAG document): {kw}"
                if msg not in structured.uncertainty:
                    structured.uncertainty.insert(0, msg)

        # Server-side MITRE ATT&CK catalog validation: flag any fabricated/unverified ID.
        combined_text = " ".join(
            [
                structured.summary,
                *structured.observed_evidence,
                structured.ai_interpretation,
            ]
        )
        _, unverified_mitre = validate_emitted_mitre_ids(db, combined_text)
        if unverified_mitre:
            mitre_warn = (
                f"MITRE VALIDATION NOTICE: Unverified technique ID(s) not present in SAFE_WITH_ME "
                f"catalog: {', '.join(unverified_mitre)}. Treat strictly as unconfirmed."
            )
            if mitre_warn not in structured.uncertainty:
                structured.uncertainty.insert(0, mitre_warn)

        # Populate grounded retrieved_knowledge bullets if citations exist and model omitted them.
        if citations and not structured.retrieved_knowledge:
            structured.retrieved_knowledge = [
                f"[{c['filename']}{' · ' + c['section'] if c.get('section') else ''}] (score={c['score']}): "
                f"{str(c.get('content', ''))[:180]}..."
                for c in citations
            ]

        # Server-side RAG citation verification: flag fabricated filenames not in retrieved chunks.
        if citations:
            from app.ai_eval.phase12 import validate_rag_citations

            cit_audit = validate_rag_citations(
                cited_text=" ".join(
                    [structured.summary, *structured.retrieved_knowledge, structured.ai_interpretation]
                ),
                explicit_citations=structured.citations,
                retrieved_chunks=citations,
            )
            if cit_audit["fabricated_citations"]:
                cit_warn = (
                    f"CITATION VALIDATION NOTICE: Unverified filename(s) not in retrieved RAG context: "
                    f"{', '.join(cit_audit['fabricated_citations'])}."
                )
                if cit_warn not in structured.uncertainty:
                    structured.uncertainty.insert(0, cit_warn)
            if not structured.citations:
                structured.citations = [
                    str(c["filename"]) for c in citations if c.get("filename")
                ]

        persisted_evidence: dict[str, Any] | None = None
        if evidence_ctx is not None or citations:
            persisted_evidence = {
                **(evidence_ctx or {}),
                "rag_citations": citations or [],
            }

        assistant_msg = AIMessage(
            conversation_id=conv.id,
            role="assistant",
            content=structured.summary,
            structured_response=structured.model_dump(mode="json"),
            observed_evidence=persisted_evidence,
            model_name=model_used,
            fallback_used=fallback_used,
            latency_ms=latency_ms,
        )
        db.add(assistant_msg)

        db.add(
            AuditLog(
                actor=actor,
                action=action,
                resource_type=context_type,
                resource_id=context_id,
                outcome="fallback" if fallback_used else "success",
                details=(
                    f"model={model_used} parsed_json={parsed_json} "
                    f"fallback={fallback_used} citations={len(citations or [])} latency_ms={latency_ms}"
                ),
            )
        )
        db.commit()
        db.refresh(assistant_msg)

        return {
            "conversation_id": conv.id,
            "message_id": assistant_msg.id,
            "context_type": context_type,
            "context_id": context_id,
            "model_name": model_used,
            "fallback_used": fallback_used,
            "parsed_json": parsed_json,
            "latency_ms": latency_ms,
            "response": structured.model_dump(mode="json"),
            "observed_evidence_raw": evidence_ctx,
            "citations": citations or [],
            "created_at": assistant_msg.created_at.isoformat(),
        }

    def chat(
        self,
        db: Session,
        *,
        message: str,
        conversation_id: str | None = None,
        include_platform_context: bool = True,
        actor: str = "soc_analyst",
    ) -> dict[str, Any]:
        history: list[dict[str, str]] = []
        if conversation_id:
            prior = db.scalars(
                select(AIMessage)
                .where(AIMessage.conversation_id == conversation_id)
                .order_by(AIMessage.created_at)
            ).all()
            history = [{"role": m.role, "content": m.content} for m in prior[-8:]]

        evidence_ctx = build_platform_overview_context(db) if include_platform_context else None
        messages = build_chat_messages(
            user_message=message,
            evidence_context=evidence_ctx,
            history=history,
        )
        return self._run_and_persist(
            db,
            action="ai.chat",
            conversation_id=conversation_id,
            title=message[:80],
            context_type="general",
            context_id=None,
            user_prompt_display=message,
            messages=messages,
            evidence_ctx=evidence_ctx,
            actor=actor,
        )

    def explain_event(
        self,
        db: Session,
        *,
        event_id: str,
        conversation_id: str | None = None,
        actor: str = "soc_analyst",
    ) -> dict[str, Any] | None:
        ctx = build_event_context(db, event_id)
        if ctx is None:
            return None
        messages = build_event_explanation_messages(ctx)
        return self._run_and_persist(
            db,
            action="ai.explain_event",
            conversation_id=conversation_id,
            title=f"Event Analysis: {event_id[:8]}",
            context_type="event",
            context_id=event_id,
            user_prompt_display=f"Explain security event {event_id}",
            messages=messages,
            evidence_ctx=ctx,
            actor=actor,
        )

    def rag_chat(
        self,
        db: Session,
        *,
        message: str,
        rag_service: Any,
        conversation_id: str | None = None,
        use_rag: bool = True,
        retrieval_mode: str = "hybrid",
        top_k: int | None = None,
        source_type: str | None = None,
        include_platform_context: bool = True,
        actor: str = "soc_analyst",
    ) -> dict[str, Any]:
        from app.services.ai.context_builder import detect_prompt_injection_signals

        history: list[dict[str, str]] = []
        if conversation_id:
            prior = db.scalars(
                select(AIMessage)
                .where(AIMessage.conversation_id == conversation_id)
                .order_by(AIMessage.created_at)
            ).all()
            history = [{"role": m.role, "content": m.content} for m in prior[-8:]]

        citations: list[dict[str, Any]] = []
        injection_warnings: list[str] = []
        if use_rag and self.settings.rag_enabled:
            retrieved = rag_service.search(
                db,
                query=message,
                mode=retrieval_mode,
                top_k=top_k,
                source_type=source_type,
            )
            citations = [r.to_dict() for r in retrieved]
            for c in citations:
                sigs = detect_prompt_injection_signals(str(c.get("content", "")))
                if sigs:
                    injection_warnings.append(
                        f"Instruction-like pattern ({', '.join(sigs)}) neutralized in '{c['filename']}'."
                    )

        evidence_ctx = build_platform_overview_context(db) if include_platform_context else None
        messages = build_chat_messages(
            user_message=message,
            evidence_context=evidence_ctx,
            knowledge_chunks=citations if citations else None,
            history=history,
        )
        return self._run_and_persist(
            db,
            action="ai.rag_chat" if use_rag else "ai.chat",
            conversation_id=conversation_id,
            title=message[:80],
            context_type="rag_chat" if use_rag else "general",
            context_id=None,
            user_prompt_display=message,
            messages=messages,
            evidence_ctx=evidence_ctx,
            citations=citations,
            knowledge_injection_warnings=injection_warnings,
            actor=actor,
        )

    def analyze_alert(
        self,
        db: Session,
        *,
        alert_id: str,
        conversation_id: str | None = None,
        rag_service: Any | None = None,
        actor: str = "soc_analyst",
    ) -> dict[str, Any] | None:
        from app.services.ai.context_builder import detect_prompt_injection_signals

        ctx = build_alert_context(db, alert_id)
        if ctx is None:
            return None

        citations: list[dict[str, Any]] = []
        injection_warnings: list[str] = []
        if rag_service is not None and self.settings.rag_enabled:
            mitre_ids = " ".join(
                str(m.get("technique_id", "")) for m in (ctx.get("mitre_mappings") or [])
            )
            query = f"{ctx.get('title', '')} {ctx.get('rule', {}).get('rule_key', '')} {mitre_ids}".strip()
            retrieved = rag_service.search(
                db,
                query=query,
                mode="hybrid",
                top_k=self.settings.rag_top_k,
            )
            citations = [r.to_dict() for r in retrieved]
            for c in citations:
                sigs = detect_prompt_injection_signals(str(c.get("content", "")))
                if sigs:
                    injection_warnings.append(
                        f"Instruction-like pattern ({', '.join(sigs)}) neutralized in '{c['filename']}'."
                    )

        messages = build_alert_analysis_messages(ctx, knowledge_chunks=citations if citations else None)
        return self._run_and_persist(
            db,
            action="ai.analyze_alert",
            conversation_id=conversation_id,
            title=f"Alert Analysis: {ctx.get('title', alert_id[:8])[:60]}",
            context_type="alert",
            context_id=alert_id,
            user_prompt_display=f"Analyze alert {alert_id} ({ctx.get('title')})",
            messages=messages,
            evidence_ctx=ctx,
            citations=citations,
            knowledge_injection_warnings=injection_warnings,
            actor=actor,
        )

    def summarize_incident(
        self,
        db: Session,
        *,
        incident_id: str,
        conversation_id: str | None = None,
        actor: str = "soc_analyst",
    ) -> dict[str, Any] | None:
        ctx = build_incident_context(db, incident_id)
        if ctx is None:
            return None
        messages = build_incident_summary_messages(ctx)
        return self._run_and_persist(
            db,
            action="ai.summarize_incident",
            conversation_id=conversation_id,
            title=f"Incident Summary: {ctx.get('title', incident_id[:8])[:60]}",
            context_type="incident",
            context_id=incident_id,
            user_prompt_display=f"Summarize correlated incident {incident_id}",
            messages=messages,
            evidence_ctx=ctx,
            actor=actor,
        )

    def explain_risk(
        self,
        db: Session,
        *,
        target_type: str,
        target_id: str,
        conversation_id: str | None = None,
        actor: str = "soc_analyst",
    ) -> dict[str, Any] | None:
        ctx = build_risk_context(db, target_type=target_type, target_id=target_id)
        if ctx is None:
            return None
        messages = build_risk_explanation_messages(ctx)
        return self._run_and_persist(
            db,
            action="ai.explain_risk",
            conversation_id=conversation_id,
            title=f"Risk Breakdown: {target_type} {target_id[:8]}",
            context_type="risk",
            context_id=f"{target_type}:{target_id}",
            user_prompt_display=f"Explain EGAP risk score for {target_type} {target_id}",
            messages=messages,
            evidence_ctx=ctx,
            actor=actor,
        )

    def list_conversations(self, db: Session, limit: int = 20) -> list[AIConversation]:
        return list(
            db.scalars(
                select(AIConversation).order_by(desc(AIConversation.updated_at)).limit(limit)
            ).all()
        )
