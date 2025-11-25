"""Language detection utility for text content.

Provides simple CJK-ratio based language detection to determine
whether content should be summarized in Chinese or English.
"""

import re


def detect_language(text: str) -> str:
    """Detect the primary language of the given text.

    Uses CJK (Chinese, Japanese, Korean) character ratio to determine
    if content is predominantly Chinese or English. A threshold of 30%
    CJK characters indicates Chinese content.

    Args:
        text: Input text to analyze (any length)

    Returns:
        Language code: "zh" for Chinese, "en" for English

    Example:
        >>> detect_language("深度学习是机器学习的分支")
        'zh'
        >>> detect_language("Deep learning is a branch of ML")
        'en'
        >>> detect_language("这是 mixed content 混合内容")
        'zh'  # >30% CJK characters
    """
    if not text:
        return "en"

    # CJK Unicode ranges (Chinese, Japanese, Korean characters)
    cjk_pattern = re.compile(r'[\u4e00-\u9fff]')

    # Count CJK characters
    cjk_chars = len(cjk_pattern.findall(text))

    # Count total non-whitespace characters
    total_chars = len(re.sub(r'\s', '', text))

    if total_chars == 0:
        return "en"

    # Calculate CJK ratio
    cjk_ratio = cjk_chars / total_chars

    # Threshold: 30% CJK characters indicates Chinese content
    return "zh" if cjk_ratio > 0.3 else "en"
