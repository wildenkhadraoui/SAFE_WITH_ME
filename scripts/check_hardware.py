#!/usr/bin/env python3
"""
SAFE_WITH_ME — Hardware & Environment Inspection Script.

Collects real, reproducible host specifications (OS, CPU, RAM, disk, GPU/VRAM,
CUDA/driver info, installed runtimes, and optional Python ML packages) without
assuming any optional dependency (psutil, torch, nvidia-smi, docker, etc.) is
installed. Outputs a readable Markdown/text summary and optional JSON report.

Usage:
    python scripts/check_hardware.py
    python scripts/check_hardware.py --json docs/hardware_snapshot.json
"""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def _run_cmd(cmd: list[str], timeout: int = 10) -> tuple[int, str, str]:
    """Run a command safely and return (returncode, stdout, stderr)."""
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
    except FileNotFoundError:
        return 127, "", "Command not found"
    except subprocess.TimeoutExpired:
        return 124, "", f"Timed out after {timeout}s"
    except OSError as exc:
        return 1, "", str(exc)


def get_os_info() -> dict[str, Any]:
    return {
        "system": platform.system(),
        "release": platform.release(),
        "version": platform.version(),
        "platform": platform.platform(),
        "architecture": platform.machine(),
        "python_version": platform.python_version(),
        "python_executable": sys.executable,
    }


def get_cpu_info() -> dict[str, Any]:
    info: dict[str, Any] = {
        "processor": platform.processor() or "Unknown",
        "logical_cores": os.cpu_count(),
        "physical_cores": None,
    }

    if platform.system() == "Windows":
        rc, out, _ = _run_cmd(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                (
                    "Get-CimInstance Win32_Processor | "
                    "Select-Object -First 1 Name,NumberOfCores,NumberOfLogicalProcessors,MaxClockSpeed | "
                    "ConvertTo-Json -Compress"
                ),
            ],
            timeout=15,
        )
        if rc == 0 and out:
            try:
                data = json.loads(out)
                info["processor"] = data.get("Name", info["processor"]).strip()
                info["physical_cores"] = data.get("NumberOfCores")
                info["logical_cores"] = data.get("NumberOfLogicalProcessors", info["logical_cores"])
                info["max_clock_mhz"] = data.get("MaxClockSpeed")
            except json.JSONDecodeError:
                pass
    elif platform.system() == "Linux":
        try:
            cpuinfo = Path("/proc/cpuinfo").read_text(encoding="utf-8", errors="ignore")
            for line in cpuinfo.splitlines():
                if line.lower().startswith("model name"):
                    info["processor"] = line.split(":", 1)[1].strip()
                    break
        except OSError:
            pass

    return info


def get_memory_info() -> dict[str, Any]:
    """Read total and available RAM without requiring psutil."""
    total_bytes: int | None = None
    available_bytes: int | None = None

    try:
        import psutil  # type: ignore

        vm = psutil.virtual_memory()
        total_bytes = int(vm.total)
        available_bytes = int(vm.available)
    except ImportError:
        if platform.system() == "Windows":
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                total_bytes = int(stat.ullTotalPhys)
                available_bytes = int(stat.ullAvailPhys)
        elif Path("/proc/meminfo").exists():
            meminfo = Path("/proc/meminfo").read_text(encoding="utf-8", errors="ignore")
            values: dict[str, int] = {}
            for line in meminfo.splitlines():
                parts = line.split(":")
                if len(parts) == 2:
                    num = parts[1].strip().split()[0]
                    if num.isdigit():
                        values[parts[0].strip()] = int(num) * 1024
            total_bytes = values.get("MemTotal")
            available_bytes = values.get("MemAvailable")

    return {
        "total_gib": round(total_bytes / (1024**3), 2) if total_bytes else None,
        "available_gib": round(available_bytes / (1024**3), 2) if available_bytes else None,
    }


def get_disk_info(target_path: Path) -> dict[str, Any]:
    usage = shutil.disk_usage(target_path)
    return {
        "path": str(target_path.resolve()),
        "total_gib": round(usage.total / (1024**3), 2),
        "used_gib": round(usage.used / (1024**3), 2),
        "free_gib": round(usage.free / (1024**3), 2),
    }


def get_gpu_info() -> dict[str, Any]:
    result: dict[str, Any] = {
        "nvidia_smi_available": False,
        "gpus": [],
        "cuda_driver_version": None,
        "nvcc_version": None,
    }

    if shutil.which("nvidia-smi"):
        rc, out, _ = _run_cmd(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.total,memory.free,driver_version",
                "--format=csv,noheader,nounits",
            ]
        )
        if rc == 0 and out:
            result["nvidia_smi_available"] = True
            for line in out.splitlines():
                parts = [p.strip() for p in line.split(",")]
                if len(parts) >= 4:
                    total_mib = float(parts[1]) if parts[1].replace(".", "", 1).isdigit() else None
                    free_mib = float(parts[2]) if parts[2].replace(".", "", 1).isdigit() else None
                    result["gpus"].append(
                        {
                            "name": parts[0],
                            "vram_total_mib": int(total_mib) if total_mib is not None else None,
                            "vram_free_mib": int(free_mib) if free_mib is not None else None,
                            "vram_total_gib": round(total_mib / 1024, 2) if total_mib is not None else None,
                            "driver_version": parts[3],
                        }
                    )

        rc2, out2, _ = _run_cmd(["nvidia-smi"])
        if rc2 == 0 and "CUDA Version:" in out2:
            after = out2.split("CUDA Version:", 1)[1].strip()
            result["cuda_driver_version"] = after.split()[0]

    if shutil.which("nvcc"):
        rc, out, _ = _run_cmd(["nvcc", "--version"])
        if rc == 0 and out:
            for line in out.splitlines():
                if "release" in line.lower():
                    result["nvcc_version"] = line.strip()
                    break

    return result


def get_tool_versions() -> dict[str, str | None]:
    checks: dict[str, list[str]] = {
        "git": ["git", "--version"],
        "node": ["node", "--version"],
        "npm": ["npm.cmd" if platform.system() == "Windows" else "npm", "--version"],
        "docker": ["docker", "--version"],
        "docker_compose": ["docker", "compose", "version"],
        "ollama": ["ollama", "--version"],
        "psql": ["psql", "--version"],
    }
    versions: dict[str, str | None] = {}
    for name, cmd in checks.items():
        if not shutil.which(cmd[0]):
            versions[name] = None
            continue
        rc, out, err = _run_cmd(cmd)
        if rc == 0 and out:
            versions[name] = out.splitlines()[0].strip()
        elif err:
            versions[name] = f"Error: {err.splitlines()[0].strip()}"
        else:
            versions[name] = None
    return versions


def get_python_ml_packages() -> dict[str, dict[str, Any]]:
    pkgs = [
        "torch",
        "transformers",
        "datasets",
        "peft",
        "trl",
        "accelerate",
        "bitsandbytes",
        "sentence_transformers",
        "chromadb",
        "fastapi",
        "sqlalchemy",
        "alembic",
        "pydantic",
        "pytest",
    ]
    status: dict[str, dict[str, Any]] = {}
    for pkg in pkgs:
        try:
            mod = __import__(pkg)
            entry: dict[str, Any] = {
                "installed": True,
                "version": getattr(mod, "__version__", "unknown"),
            }
            if pkg == "torch":
                entry["cuda_available"] = bool(mod.cuda.is_available())
                entry["cuda_version"] = mod.version.cuda
            status[pkg] = entry
        except ImportError:
            status[pkg] = {"installed": False, "version": None}
    return status


def assess_ai_compatibility(report: dict[str, Any]) -> dict[str, Any]:
    ram_gib = report["memory"].get("total_gib") or 0.0
    gpus = report["gpu"].get("gpus") or []
    max_vram_gib = max((g.get("vram_total_gib") or 0.0 for g in gpus), default=0.0)
    has_nvidia = len(gpus) > 0

    if not has_nvidia or max_vram_gib < 4.0:
        tier = "cpu_only_or_low_vram"
        recommended_model = "Qwen2.5-0.5B-Instruct or Qwen2.5-1.5B-Instruct (CPU Q4_K_M)"
        quantization = "4-bit GGUF (Q4_K_M) for inference"
        local_finetuning = "Impractical locally; use optional Google Colab / Kaggle T4 GPU."
        lora_config = {
            "method": "QLoRA (external GPU recommended)",
            "batch_size": 1,
            "gradient_accumulation_steps": 16,
            "max_seq_length": 512,
            "lora_r": 8,
            "lora_alpha": 16,
        }
    elif max_vram_gib < 8.0:
        tier = "entry_gpu_6gb"
        recommended_model = "Qwen2.5-1.5B-Instruct (primary) / Qwen2.5-3B-Instruct (inference Q4_K_M)"
        quantization = "Q4_K_M (Ollama inference) / 4-bit NF4 (QLoRA fine-tuning)"
        local_finetuning = (
            "Feasible for Qwen2.5-1.5B-Instruct with QLoRA (4-bit NF4, gradient checkpointing). "
            "Qwen2.5-3B-Instruct QLoRA is tight on 6 GB VRAM; prefer WSL2 or optional Colab/Kaggle T4."
        )
        lora_config = {
            "method": "QLoRA (4-bit NF4)",
            "batch_size": 1,
            "gradient_accumulation_steps": 16,
            "max_seq_length": 512,
            "lora_r": 8,
            "lora_alpha": 16,
            "gradient_checkpointing": True,
        }
    elif max_vram_gib < 16.0:
        tier = "mid_gpu_8_to_15gb"
        recommended_model = "Qwen2.5-3B-Instruct or Qwen2.5-7B-Instruct (Q4_K_M)"
        quantization = "Q4_K_M (inference) / 4-bit NF4 (QLoRA)"
        local_finetuning = "Feasible locally with QLoRA for 3B and 7B (with gradient checkpointing)."
        lora_config = {
            "method": "QLoRA (4-bit NF4)",
            "batch_size": 2,
            "gradient_accumulation_steps": 8,
            "max_seq_length": 1024,
            "lora_r": 16,
            "lora_alpha": 32,
            "gradient_checkpointing": True,
        }
    else:
        tier = "high_gpu_16gb_plus"
        recommended_model = "Qwen2.5-7B-Instruct"
        quantization = "Q4_K_M / FP16 (inference) / 4-bit NF4 or FP16 LoRA"
        local_finetuning = "Feasible locally with LoRA/QLoRA."
        lora_config = {
            "method": "QLoRA or FP16 LoRA",
            "batch_size": 4,
            "gradient_accumulation_steps": 4,
            "max_seq_length": 2048,
            "lora_r": 16,
            "lora_alpha": 32,
            "gradient_checkpointing": True,
        }

    return {
        "hardware_tier": tier,
        "system_ram_gib": ram_gib,
        "max_vram_gib": max_vram_gib,
        "recommended_model": recommended_model,
        "quantization": quantization,
        "inference_runtime": "Ollama (Q4_K_M GGUF) for SOC service; HF Transformers + PEFT for controlled A/B evaluation",
        "local_finetuning_feasibility": local_finetuning,
        "suggested_lora_config": lora_config,
        "optional_external_training": max_vram_gib < 12.0,
    }


def format_report(report: dict[str, Any]) -> str:
    os_info = report["os"]
    cpu = report["cpu"]
    mem = report["memory"]
    disk = report["disk"]
    gpu = report["gpu"]
    tools = report["tools"]
    ai = report["ai_assessment"]
    pkgs = report["python_packages"]

    lines = [
        "=== SAFE_WITH_ME Hardware & Environment Report ===",
        f"Timestamp (UTC): {report['timestamp_utc']}",
        "",
        "[Operating System & Python]",
        f"  OS: {os_info['platform']}",
        f"  Architecture: {os_info['architecture']}",
        f"  Python: {os_info['python_version']} ({os_info['python_executable']})",
        "",
        "[CPU & Memory]",
        f"  CPU: {cpu['processor']}",
        f"  Physical cores: {cpu.get('physical_cores') or 'Unknown'} | Logical cores: {cpu.get('logical_cores')}",
        f"  RAM: {mem.get('total_gib')} GiB total | {mem.get('available_gib')} GiB available",
        "",
        "[Disk]",
        f"  Path: {disk['path']}",
        f"  Total: {disk['total_gib']} GiB | Used: {disk['used_gib']} GiB | Free: {disk['free_gib']} GiB",
        "",
        "[GPU & CUDA]",
        f"  nvidia-smi available: {gpu['nvidia_smi_available']}",
        f"  CUDA (driver max): {gpu['cuda_driver_version'] or 'Not detected'}",
        f"  nvcc (CUDA Toolkit): {gpu['nvcc_version'] or 'Not installed'}",
    ]
    if gpu["gpus"]:
        for idx, g in enumerate(gpu["gpus"]):
            lines.append(
                f"  GPU {idx}: {g['name']} | VRAM: {g['vram_total_mib']} MiB "
                f"(free: {g['vram_free_mib']} MiB) | Driver: {g['driver_version']}"
            )
    else:
        lines.append("  No NVIDIA GPU detected via nvidia-smi.")

    lines.extend(["", "[Installed CLI Tools]"])
    for name, version in tools.items():
        lines.append(f"  {name}: {version or 'NOT FOUND'}")

    lines.extend(["", "[Python Packages (current interpreter)]"])
    for name, info in pkgs.items():
        if info["installed"]:
            extra = ""
            if name == "torch":
                extra = f" (cuda_available={info.get('cuda_available')}, cuda={info.get('cuda_version')})"
            lines.append(f"  {name}: {info['version']}{extra}")
        else:
            lines.append(f"  {name}: NOT INSTALLED")

    lines.extend(
        [
            "",
            "[AI Compatibility Assessment]",
            f"  Tier: {ai['hardware_tier']}",
            f"  Recommended model: {ai['recommended_model']}",
            f"  Quantization: {ai['quantization']}",
            f"  Inference runtime: {ai['inference_runtime']}",
            f"  Local fine-tuning: {ai['local_finetuning_feasibility']}",
            f"  Suggested LoRA config: {json.dumps(ai['suggested_lora_config'])}",
        ]
    )
    return "\n".join(lines)


def collect_report() -> dict[str, Any]:
    report: dict[str, Any] = {
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "os": get_os_info(),
        "cpu": get_cpu_info(),
        "memory": get_memory_info(),
        "disk": get_disk_info(Path.cwd()),
        "gpu": get_gpu_info(),
        "tools": get_tool_versions(),
        "python_packages": get_python_ml_packages(),
    }
    report["ai_assessment"] = assess_ai_compatibility(report)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect host hardware for SAFE_WITH_ME.")
    parser.add_argument(
        "--json",
        type=Path,
        default=None,
        help="Optional path to write the machine-readable JSON report.",
    )
    args = parser.parse_args()

    report = collect_report()
    print(format_report(report))

    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"\nJSON report saved to: {args.json}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
