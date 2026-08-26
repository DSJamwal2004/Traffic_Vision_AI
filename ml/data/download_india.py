"""
ml/data/download_india.py

Dataset acquisition script for the Pune Heterogeneous Traffic Count Dataset (Jan 2023).
Downloads raw artifacts from Mendeley Data and verifies SHA-256 checksums.

DOI: 10.17632/xnf2k6n288.1
License: Creative Commons Attribution 4.0 International (CC BY 4.0)

Usage:
    python ml/data/download_india.py [--output-dir ml/data/raw/india] [--force]
"""
from __future__ import annotations

import argparse
import hashlib
import logging
import sys
import urllib.request
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

PUNE_DATASET_REGISTRY = {
    "data_dictionary": {
        "filename": "data_dictionary.csv",
        "url": "https://data.mendeley.com/public-files/datasets/xnf2k6n288/files/713bf569-9e37-4ef2-af25-43ba5f7099ad/file_downloaded",
        "sha256": "5205af4d4959a2cb1864663d06cff8be0a56be599922e53513dd5b9c51ea3ddc",
    },
    "traffic_archive": {
        "filename": "traffic.zip",
        "url": "https://data.mendeley.com/public-files/datasets/xnf2k6n288/files/bff98c05-cad1-4978-862b-c455b437122a/file_downloaded",
        "sha256": "648e9c33dfa8feeb48c8f3d25abff7625c8c69e117324cdf20254c566ccd03c4",
    },
    "readme": {
        "filename": "README.docx",
        "url": "https://data.mendeley.com/public-files/datasets/xnf2k6n288/files/83175ec7-5e8e-4ed0-bffb-c86b5921503e/file_downloaded",
        "sha256": "18b4d0a40cec675a9773b10aca8937d983a7d1c9395d5c2b5a84f89068a5f678",
    },
}


def compute_sha256(filepath: Path | str) -> str:
    """Calculate the SHA-256 hash of a local file."""
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def download_file(
    url: str,
    target_path: Path,
    expected_sha256: str | None = None,
    force: bool = False,
) -> bool:
    """
    Download a file from URL to target_path with SHA-256 verification.
    """
    target_path.parent.mkdir(parents=True, exist_ok=True)

    if target_path.exists() and not force:
        if expected_sha256:
            actual_sha = compute_sha256(target_path)
            if actual_sha == expected_sha256:
                logger.info("File already exists with verified checksum: %s", target_path.name)
                return True
            logger.warning(
                "Checksum mismatch for %s. Re-downloading. (expected=%s, actual=%s)",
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
        with urllib.request.urlopen(req, timeout=120) as response, open(target_path, "wb") as out_file:
            block_size = 65536
            while chunk := response.read(block_size):
                out_file.write(chunk)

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

        logger.info(
            "Successfully downloaded and verified: %s (%d bytes)",
            target_path.name,
            target_path.stat().st_size,
        )
        return True

    except Exception as exc:
        logger.error("Failed to download %s: %s", url, exc)
        if target_path.exists():
            target_path.unlink(missing_ok=True)
        return False


def acquire_pune_dataset(
    output_dir: Path | str = "ml/data/raw/india",
    force: bool = False,
) -> bool:
    """
    Download and verify all artifacts for the Pune Heterogeneous Traffic dataset.

    Args:
        output_dir: Target directory for raw files.
        force: Overwrite existing valid files if True.

    Returns:
        True if all files are downloaded and verified successfully.
    """
    target_dir = Path(output_dir)
    target_dir.mkdir(parents=True, exist_ok=True)

    all_success = True
    for key, meta in PUNE_DATASET_REGISTRY.items():
        dst = target_dir / meta["filename"]
        success = download_file(
            url=meta["url"],
            target_path=dst,
            expected_sha256=meta["sha256"],
            force=force,
        )
        if not success:
            all_success = False

    return all_success


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Download and verify the Pune Heterogeneous Traffic Count Dataset."
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="ml/data/raw/india",
        help="Destination directory for raw files (default: ml/data/raw/india)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force re-download even if files already exist",
    )

    args = parser.parse_args()
    success = acquire_pune_dataset(output_dir=args.output_dir, force=args.force)

    if not success:
        sys.exit(1)


if __name__ == "__main__":
    main()
