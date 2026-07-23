from __future__ import annotations

from collections import Counter
from pathlib import Path
import re
import statistics
import time

import cv2
import numpy as np
import pytesseract

from capture import capture_region


GENERAL_CONFIGS = (
    "--oem 3 --psm 7 -c tessedit_char_whitelist=0123456789,",
    "--oem 3 --psm 8 -c tessedit_char_whitelist=0123456789,",
)


def configure_tesseract(config: dict) -> None:
    path = config.get("tesseract_path")
    if path:
        pytesseract.pytesseract.tesseract_cmd = path


def preprocess_number(image: np.ndarray) -> list[np.ndarray]:
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    enlarged = cv2.resize(gray, None, fx=5, fy=5, interpolation=cv2.INTER_CUBIC)
    denoised = cv2.GaussianBlur(enlarged, (3, 3), 0)

    _, otsu = cv2.threshold(
        denoised, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU
    )
    adaptive = cv2.adaptiveThreshold(
        denoised,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        31,
        5,
    )

    variants = [otsu, cv2.bitwise_not(otsu), adaptive, cv2.bitwise_not(adaptive)]
    output: list[np.ndarray] = []
    for variant in variants:
        output.append(
            cv2.copyMakeBorder(
                variant, 28, 28, 28, 28, cv2.BORDER_CONSTANT, value=255
            )
        )
    return output


def normalize_ocr(raw: str) -> str:
    return re.sub(r"[^0-9,]", "", raw.strip())


def parse_strict_value(text: str, value_type: str, stash_multiplier: int = 1_000_000) -> int | None:
    text = normalize_ocr(text)

    if value_type == "koen":
        # Expected visible format: xxx,xxx
        if not re.fullmatch(r"\d{1,3},\d{3}", text):
            return None
        return int(text.replace(",", ""))

    if value_type == "stash":
        # Expected visible format: exactly three digits, treated as millions by default.
        if not re.fullmatch(r"\d{3}", text):
            return None
        return int(text) * int(stash_multiplier)

    if value_type == "kills":
        if not re.fullmatch(r"\d{1,3}", text):
            return None
        return int(text)

    return None


def read_number_from_image(
    image: np.ndarray,
    value_type: str,
    stash_multiplier: int = 1_000_000,
) -> list[int]:
    values: list[int] = []
    for processed in preprocess_number(image):
        for ocr_config in GENERAL_CONFIGS:
            raw = pytesseract.image_to_string(processed, config=ocr_config)
            value = parse_strict_value(raw, value_type, stash_multiplier)
            if value is not None:
                values.append(value)
    return values


def read_stable_number(
    region: dict[str, int],
    value_type: str,
    sample_count: int = 5,
    delay_seconds: float = 0.12,
    debug_name: str | None = None,
    stash_multiplier: int = 1_000_000,
) -> tuple[int | None, float, list[int]]:
    all_candidates: list[int] = []
    debug_dir = Path("debug")
    debug_dir.mkdir(exist_ok=True)

    for sample_index in range(sample_count):
        image = capture_region(region)
        if debug_name:
            cv2.imwrite(
                str(debug_dir / f"{debug_name}_{sample_index}_raw.png"),
                image,
            )

        image_values = read_number_from_image(
            image, value_type=value_type, stash_multiplier=stash_multiplier
        )
        if image_values:
            all_candidates.append(int(statistics.median(image_values)))
        time.sleep(delay_seconds)

    if not all_candidates:
        return None, 0.0, []

    counts = Counter(all_candidates)
    value, count = counts.most_common(1)[0]
    confidence = count / len(all_candidates)

    if confidence < 0.60:
        return None, confidence, all_candidates

    return value, confidence, all_candidates


TEXT_CONFIGS = (
    "--oem 3 --psm 6",
    "--oem 3 --psm 7",
    "--oem 3 --psm 11",
)


def preprocess_text(image: np.ndarray) -> list[np.ndarray]:
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    enlarged = cv2.resize(gray, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    denoised = cv2.GaussianBlur(enlarged, (3, 3), 0)
    _, otsu = cv2.threshold(
        denoised, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU
    )
    return [
        enlarged,
        otsu,
        cv2.bitwise_not(otsu),
    ]


def normalize_text(raw: str) -> str:
    text = raw.upper()
    text = re.sub(r"[^A-Z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def read_text_from_image(image: np.ndarray) -> tuple[str, list[str]]:
    readings: list[str] = []
    for processed in preprocess_text(image):
        for ocr_config in TEXT_CONFIGS:
            raw = pytesseract.image_to_string(processed, config=ocr_config)
            normalized = normalize_text(raw)
            if normalized:
                readings.append(normalized)

    combined = " | ".join(dict.fromkeys(readings))
    return combined, readings


def keyword_match(
    text: str,
    success_keywords: list[str],
    failure_keywords: list[str],
) -> tuple[str | None, str | None]:
    normalized = normalize_text(text)

    success = [
        normalize_text(keyword)
        for keyword in success_keywords
        if normalize_text(keyword) and normalize_text(keyword) in normalized
    ]
    failure = [
        normalize_text(keyword)
        for keyword in failure_keywords
        if normalize_text(keyword) and normalize_text(keyword) in normalized
    ]

    if success and not failure:
        return "extracted", max(success, key=len)
    if failure and not success:
        return "failed", max(failure, key=len)

    # When both groups appear, prefer the longest, most-specific phrase.
    if success or failure:
        best_success = max(success, key=len) if success else ""
        best_failure = max(failure, key=len) if failure else ""
        if len(best_success) > len(best_failure):
            return "extracted", best_success
        if len(best_failure) > len(best_success):
            return "failed", best_failure

    return None, None
