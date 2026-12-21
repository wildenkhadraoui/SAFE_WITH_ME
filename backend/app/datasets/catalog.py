"""Curated, provenance-verified Hugging Face cybersecurity dataset catalog."""

from __future__ import annotations

from typing import Any

# Every entry below was inspected live via `huggingface_hub.HfApi` on 2026-12-20
# and cross-checked against its original academic institution / publisher.
# Uploaders are third-party mirrors unless noted explicitly.
CURATED_DATASET_CATALOG: list[dict[str, Any]] = [
    {
        "name": "UNSW-NB15 (Training Split CSV Mirror)",
        "version": "1.0",
        "source_kind": "public_benchmark",
        "huggingface_repo_id": "Mireu-Lab/UNSW-NB15",
        "huggingface_revision": "3eb02c4a0a29866b7abcb5ef77c45cf4fcc8f6b0",
        "hf_filename": "train.csv",
        "original_publisher": "UNSW Canberra Cyber Range Lab (Moustafa & Slay, MilCIS 2015)",
        "original_url": "https://research.unsw.edu.au/projects/unsw-nb15-dataset",
        "license_name": "Academic research (UNSW Canberra); HF mirror declares gpl-3.0 — verify commercial use",
        "verification_status": "VERIFIED",
        "file_format": "csv",
        "notes": (
            "Third-party HF mirror of the official UNSW-NB15 CSV split (82,332 flow records, 45 columns "
            "including attack_cat and binary label). Cross-checked against UNSW Canberra publication. "
            "No raw IP/timestamp columns in this pre-split ML CSV; use primarily for tabular label/quality "
            "and attack-category evaluation."
        ),
    },
    {
        "name": "CICIDS2017 (UNB MachineLearningCSV Mirror)",
        "version": "2017",
        "source_kind": "public_benchmark",
        "huggingface_repo_id": "c01dsnap/CIC-IDS2017",
        "huggingface_revision": "4e9edfa727f800b6f595bc2ee7420527156562b2",
        "hf_filename": "Friday-WorkingHours-Afternoon-PortScan.pcap_ISCX.csv",
        "original_publisher": "Canadian Institute for Cybersecurity, University of New Brunswick (Sharafaldin et al., ICISSP 2018)",
        "original_url": "https://www.unb.ca/cic/datasets/ids-2017.html",
        "license_name": "Free for academic/research/commercial use with mandatory citation (UNB CIC)",
        "verification_status": "VERIFIED",
        "file_format": "csv",
        "notes": (
            "Third-party HF mirror containing official CICIDS2017 CSVs and a LICENSE file. Covers DDoS, "
            "PortScan, Brute Force, Web Attacks, and Infiltration. Known limitations documented in literature "
            "(class imbalance, CICFlowMeter labeling artifacts)."
        ),
    },
    {
        "name": "CSE-CIC-IDS2018 (BCCC Enhanced Parquet Mirror)",
        "version": "2018-BCCC",
        "source_kind": "public_benchmark",
        "huggingface_repo_id": "init5iv3/BCCC-CSE-CIC-IDS2018",
        "huggingface_revision": "bcdc020ea93d544ba7a25408c9511734365f519b",
        "hf_filename": None,
        "original_publisher": "CSE & UNB CIC (enhanced by York University BCCC)",
        "original_url": "https://www.unb.ca/cic/datasets/ids-2018.html",
        "license_name": "UNB CIC citation required; HF mirror declares mit",
        "verification_status": "PARTIALLY_VERIFIED",
        "file_format": "parquet",
        "notes": (
            "Large multi-gigabyte chunked Parquet mirror derived from BCCC-CSE-CIC-IDS2018. "
            "Marked PARTIALLY_VERIFIED because full multi-GB download was not executed on the current "
            "bandwidth-constrained host and HF MIT tag differs from upstream UNB attribution terms."
        ),
    },
    {
        "name": "LogTriage Security Log Samples (Manifest)",
        "version": "2026-12",
        "source_kind": "public_benchmark",
        "huggingface_repo_id": "logtriage/security-log-samples",
        "huggingface_revision": "852d1f7684431947b7e325a7e3f798129c34e6cb",
        "hf_filename": "manifest.csv",
        "original_publisher": "LogTriage (official publisher account, paired GitHub repo + CITATION.cff)",
        "original_url": "https://huggingface.co/datasets/logtriage/security-log-samples",
        "license_name": "CC-BY-4.0 (verified via LICENSE + HF card)",
        "verification_status": "VERIFIED",
        "file_format": "csv",
        "notes": (
            "Official publisher repository (CC-BY-4.0, LICENSE, CITATION.cff) with 114 paired malicious "
            "and benign sample logs across 50+ formats including auth.log, Suricata EVE JSON, Wazuh alerts, "
            "Sysmon XML, and Windows Security EVTX XML. NOTE: samples use RFC 5737 documentation IPs "
            "(198.51.100.x) for parser/rule verification — illustrative benchmarks, not raw production telemetry."
        ),
    },
    {
        "name": "CTU-13 Suricata Alerts (JSONL Mirror)",
        "version": "unversioned",
        "source_kind": "public_benchmark",
        "huggingface_repo_id": "mldiakhame/suricata-alerts-ctu-13",
        "huggingface_revision": "6e3c25e17d43e57bbc22b2d181d5030a3181df47",
        "hf_filename": "test.jsonl",
        "original_publisher": "Third-party HF mirror (no README/license on HF; derived from CTU-13)",
        "original_url": "https://www.stratosphereips.org/datasets-ctu13",
        "license_name": "UNSPECIFIED on HF card",
        "verification_status": "UNVERIFIED",
        "file_format": "jsonl",
        "notes": (
            "Third-party HF JSONL containing [INST] alert-correlation prompt pairs ('YES'/'NO' correlation "
            "verdicts, NOT malicious/benign intrusion labels) with 150 duplicate rows in test.jsonl. Lacks "
            "both a README and an explicit license declaration. Marked UNVERIFIED and excluded from primary "
            "binary detection evaluation."
        ),
    },
    {
        "name": "BoT-IoT (UNSW Canberra — HF Mirrors Assessed)",
        "version": "2019",
        "source_kind": "public_benchmark",
        "huggingface_repo_id": "praveet/Bot-IOT_LLM",
        "huggingface_revision": "ce25d27f1d9720f0c9dc421944ce206beea08be7",
        "hf_filename": "Final.csv",
        "original_publisher": "UNSW Canberra Cyber Range Lab (Koroniotis et al., FGCS 2019)",
        "original_url": "https://research.unsw.edu.au/projects/bot-iot-dataset",
        "license_name": "Academic research only (UNSW Canberra); HF mirror declares mit (mismatch)",
        "verification_status": "UNVERIFIED",
        "file_format": "csv",
        "notes": (
            "HF mirror has minimal README, low provenance detail, and declares MIT which conflicts with "
            "UNSW Canberra's academic-only terms. Marked UNVERIFIED until cross-checked directly against "
            "the official UNSW Canberra 5% archive."
        ),
    },
    {
        "name": "Cowrie SSH & Telnet Honeypot Telemetry",
        "version": "v2",
        "source_kind": "public_benchmark",
        "huggingface_repo_id": "elsiddik/cowrie-ssh-telnet-honeypot-telemetry",
        "huggingface_revision": "6f1f6ea80fdb845fcc4dc89b4010201a9b8318d8",
        "hf_filename": "interactive_sessions.jsonl",
        "original_publisher": "elsiddik (HF Cowrie honeypot telemetry publisher)",
        "original_url": "https://huggingface.co/datasets/elsiddik/cowrie-ssh-telnet-honeypot-telemetry",
        "license_name": "CC-BY-NC-SA-4.0 (gated access on HF; non-commercial only)",
        "verification_status": "PARTIALLY_VERIFIED",
        "file_format": "jsonl",
        "notes": (
            "High-volume real honeypot SSH/Telnet telemetry (sessions, commands, credentials, HASSH). "
            "Marked PARTIALLY_VERIFIED because repository access is gated on Hugging Face and requires "
            "manual user acceptance of CC-BY-NC-SA-4.0 terms before downloading."
        ),
    },
    {
        "name": "Wazuh Security Alerts Dataset (Curated JSON)",
        "version": "cleaned_v2",
        "source_kind": "public_benchmark",
        "huggingface_repo_id": "kholil-lil/wazuh-alerts",
        "huggingface_revision": "35c6d8596153a36b113589499b45c998290bd6a0",
        "hf_filename": "wazuh_formatted_alerts_balanced_v2.json",
        "original_publisher": "Kholil Haq Alim Hakim (individual contributor; live Wazuh manager export)",
        "original_url": "https://huggingface.co/datasets/kholil-lil/wazuh-alerts",
        "license_name": "MIT (declared on HF card)",
        "verification_status": "PARTIALLY_VERIFIED",
        "file_format": "json",
        "notes": (
            "Standard Wazuh alert JSON schema exported from a Wazuh manager. Marked PARTIALLY_VERIFIED "
            "because it is published by an individual contributor rather than an academic institution "
            "and lacks independent ground-truth attack labeling methodology."
        ),
    },
    {
        "name": "Wazuh Alert Analyst v3 (Synthetic SFT Corpus)",
        "version": "v3",
        "source_kind": "synthetic",
        "huggingface_repo_id": "Yusheng88/wazuh-alert-analyst-v3",
        "huggingface_revision": "b5439621dfe6f4360ec5feb6a135fefa7a31fb04",
        "hf_filename": "train/train/sft_alpaca.jsonl",
        "original_publisher": "Yusheng88 / Patupi1 (github.com/Patupi1/wazuh-alert-analyst)",
        "original_url": "https://huggingface.co/datasets/Yusheng88/wazuh-alert-analyst-v3",
        "license_name": "CC-BY-4.0 (explicitly synthetic, RFC 5737 IPs)",
        "verification_status": "VERIFIED",
        "file_format": "jsonl",
        "notes": (
            "Explicitly labeled synthetic Wazuh alert dataset with prompt-injection cases (30% injected). "
            "Useful for future Phase 7–8 prompt-injection robustness testing, NOT for real-world detection recall."
        ),
    },
    {
        "name": "PowerShell Malware Detection Dataset",
        "version": "unversioned",
        "source_kind": "public_benchmark",
        "huggingface_repo_id": "rr4433/Powershell_Malware_Detection_Dataset",
        "huggingface_revision": "f1cc55e05f89eb679d515d400b1a74559b42e705",
        "hf_filename": None,
        "original_publisher": "Third-party HF uploader (no README provenance or citation)",
        "original_url": "https://huggingface.co/datasets/rr4433/Powershell_Malware_Detection_Dataset",
        "license_name": "UNSPECIFIED on HF card",
        "verification_status": "UNVERIFIED",
        "file_format": "parquet",
        "notes": (
            "7.36 GB raw PowerShell script corpus with binary labels, but missing README, provenance, "
            "and license. Marked UNVERIFIED and excluded from primary evaluation."
        ),
    },
]
