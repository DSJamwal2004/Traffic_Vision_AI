"""
ml/data/download_pems.py

Dataset acquisition script for Caltrans PeMS (Performance Measurement System).
Downloads the benchmark PeMS08 and PeMS04 traffic datasets and verifies SHA-256 checksums.

Usage:
    python ml/data/download_pems.py [--dataset pems08|pems04] [--force]
"""
from __future__ import annotations

import argparse
import hashlib
import logging
import os
import sys
import urllib.request
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

# Primary & fallback download URLs for Caltrans PeMS datasets
DATASET_REGISTRY = {
    "pems08": {
        "npz": {
            "url": "https://raw.githubusercontent.com/guoshnBJTU/ASTGNN/main/data/PEMS08/PEMS08.npz",
            "filename": "PEMS08.npz",
            "sha256": "e1d03ce74e9fb79149e6e7c37c680214822c4a285baa2f42278cacabcd25c075",
            "size_bytes": 18525419,
        },
        "csv": {
            "url": "https://raw.githubusercontent.com/guoshnBJTU/ASTGNN/main/data/PEMS08/PEMS08.csv",
            "filename": "PEMS08.csv",
            "sha256": "859d68e7583ed4e6016588eaaca494d3ece286dae361614c5c1833017f87eaa7",
            "size_bytes": 4032,
        },
    },
    "pems04": {
        "npz": {
            "url": "https://raw.githubusercontent.com/guoshnBJTU/ASTGNN/main/data/PEMS04/PEMS04.npz",
            "filename": "PEMS04.npz",
            "sha256": "8f8b5f36e4f3a464c243a0d5c0738e4a13f7902bbff48e56b4bc1d88a10787e9",
            "size_bytes": 32956284,
        },
        "csv": {
            "url": "https://raw.githubusercontent.com/guoshnBJTU/ASTGNN/main/data/PEMS04/PEMS04.csv",
            "filename": "PEMS04.csv",
            "sha256": "099a4e9b986e680457639f75ec5845946e3d2319efb4b9b73673e4a2c5ea6198",
            "size_bytes": 4852,
        },
    },
}


def compute_sha256(filepath: Path | str) -> str:
    """Calculate the SHA-256 hash of a local file."""
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def download_file(url: str, target_path: Path, expected_sha256: str | None = None, force: bool = False) -> bool:
    """
    Download a file from URL to target_path with optional SHA-256 verification.

    Args:
        url: Remote download URL.
        target_path: Local filesystem destination.
        expected_sha256: Optional expected hex digest.
        force: Overwrite existing valid file if True.

    Returns:
        True if download succeeded or file already valid, False otherwise.
    """
    target_path.parent.mkdir(parents=True, exist_ok=True)

    if target_path.exists() and not force:
        if expected_sha256:
            actual_sha = compute_sha256(target_path)
            if actual_sha == expected_sha256:
                logger.info("File already exists with verified checksum: %s", target_path.name)
                return True
            logger.warning(
                "Checksum mismatch for existing file %s. Re-downloading. (expected=%s, actual=%s)",
                target_path.name,
                expected_sha256[:8],
                actual_sha[:8],
            )
        else:
            logger.info("File already exists: %s", target_path.name)
            return True

    logger.info("Downloading %s -> %s", url, target_path)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "TrafficVision-AI/1.0"})
        with urllib.request.urlopen(req, timeout=60) as response, open(target_path, "wb") as out_file:
            total_size = int(response.headers.get("Content-Length", 0))
            downloaded = 0
            block_size = 65536

            while chunk := response.read(block_size):
                out_file.write(chunk)
                downloaded += len(chunk)

        if expected_sha256:
            actual_sha = compute_sha256(target_path)
            if actual_sha != expected_sha256:
                logger.error(
                    "Download failed checksum verification: %s (expected=%s, actual=%s)",
                    target_path.name,
                    expected_sha256,
                    actual_sha,
                )
                target_path.unlink(missing_ok=True)
                return False

        logger.info("Successfully downloaded and verified: %s (%d bytes)", target_path.name, target_path.stat().st_size)
        return True

    except Exception as exc:
        logger.error("Failed to download %s: %s", url, exc)
        if target_path.exists():
            target_path.unlink(missing_ok=True)
        return False


def acquire_pems_dataset(dataset_name: str = "pems08", output_dir: Path | str = "ml/data/raw", force: bool = False) -> bool:
    """
    Download and verify all artifacts for the specified PeMS dataset.

    Args:
        dataset_name: 'pems08' (default) or 'pems04'.
        output_dir: Destination directory for raw artifacts.
        force: Force re-download even if files exist.

    Returns:
        True if all dataset files are verified and present.
    """
    dataset_key = dataset_name.lower()
    if dataset_key not in DATASET_REGISTRY:
        raise ValueError(f"Unknown dataset '{dataset_name}'. Available: {list(DATASET_REGISTRY.keys())}")

    target_dir = Path(output_dir)
    target_dir.mkdir(parents=True, exist_ok=True)

    files_info = DATASET_REGISTRY[dataset_key]
    all_success = True

    for file_type, meta in files_info.items():
        dst_path = target_dir / meta["filename"]
        success = download_file(
            url=meta["url"],
            target_path=dst_path,
            expected_sha256=meta["sha256"],
            force=force,
        )
        if not success:
            all_success = False

    return all_success


def main() -> None:
    parser = argparse.ArgumentParser(description="Download and verify Caltrans PeMS traffic benchmark datasets.")
    parser.add_argument(
        "--dataset",
        type=str,
        default="pems08",
        choices=["pems08", "pems04"],
        help="Dataset name to acquire (default: pems08)",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="ml/data/raw",
        help="Destination directory for raw files (default: ml/data/raw)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force re-download even if files already exist",
    )

    args = parser.parse_args()
    success = acquire_pems_dataset(
        dataset_name=args.dataset,
        output_dir=args.output_dir,
        force=args.force,
    )

    if not success:
        sys.exit(1)


if __name__ == "__main__":
    main()
