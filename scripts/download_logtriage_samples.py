"""Download paired CC-BY-4.0 raw host/IDS log samples from logtriage/security-log-samples
(pinned commit SHA) into gitignored data/datasets/logtriage_samples/ with SHA-256 manifest.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from huggingface_hub import hf_hub_download

ROOT = Path(__file__).resolve().parents[1]
REPO_ID = "logtriage/security-log-samples"
REVISION = "852d1f7684431947b7e325a7e3f798129c34e6cb"

TARGET_SAMPLES = [
    ("samples/auth-log/benign/authlog_normal.log", "linux_auth", "benign"),
    ("samples/auth-log/malicious/authlog_brute_force.log", "linux_auth", "malicious"),
    ("samples/suricata/benign/suricata_normal_traffic.json", "suricata", "benign"),
    ("samples/suricata/malicious/suricata_port_scan.json", "suricata", "malicious"),
    ("samples/wazuh/benign/wazuh_normal.json", "wazuh", "benign"),
    ("samples/wazuh/malicious/wazuh_brute_force.json", "wazuh", "malicious"),
    ("samples/sysmon/benign/sysmon_normal.xml", "sysmon_xml", "benign"),
    ("samples/sysmon/malicious/sysmon_attack.xml", "sysmon_xml", "malicious"),
    ("samples/evtx/benign/windows_normal_logons.xml", "windows_evtx_xml", "benign"),
    ("samples/evtx/malicious/windows_brute_force.xml", "windows_evtx_xml", "malicious"),
    ("samples/evtx/malicious/windows_kerberoasting.xml", "windows_evtx_xml", "malicious"),
]


def main() -> None:
    out_dir = ROOT / "data" / "datasets" / "logtriage_samples"
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest: list[dict[str, object]] = []

    for hf_path, telemetry_type, label in TARGET_SAMPLES:
        cached = hf_hub_download(
            repo_id=REPO_ID,
            filename=hf_path,
            revision=REVISION,
            repo_type="dataset",
        )
        raw = Path(cached).read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        dest_name = f"{telemetry_type}__{label}__{Path(hf_path).name}"
        dest = out_dir / dest_name
        dest.write_bytes(raw)
        manifest.append(
            {
                "repo_id": REPO_ID,
                "revision": REVISION,
                "hf_path": hf_path,
                "telemetry_type": telemetry_type,
                "original_label": label,
                "local_path": str(dest.relative_to(ROOT)).replace("\\", "/"),
                "size_bytes": len(raw),
                "sha256": sha,
            }
        )
        print(f"  [OK] {hf_path} -> {dest_name} ({len(raw)} B, sha256={sha[:12]}...)")

    manifest_path = out_dir / "samples_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Saved manifest -> {manifest_path}")


if __name__ == "__main__":
    main()
