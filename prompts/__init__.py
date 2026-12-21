"""
Dynamic prompt loader based on country.

This module provides a unified interface to load country-specific prompts.
When a node imports from prompts, it automatically gets the correct country's prompts.

Usage in nodes:
    from prompts import get_system_prompts, get_user_prompts

    def my_node(state):
        country = state.get('country')  # Must be set — no fallback
        sys_prompts = get_system_prompts(country)
        user_prompts = get_user_prompts(country)

        # Use prompts
        prompt = sys_prompts.code_generator_system(...)
"""

import importlib
import logging
from typing import Any

_logger = logging.getLogger(__name__)

# Cache loaded modules to avoid repeated imports
_system_prompts_cache = {}
_user_prompts_cache = {}

SUPPORTED_COUNTRIES = ['India', 'Thailand','Vietnam','FGM']


def get_system_prompts(country: str):
    """
    Load system_prompts module for the specified country.

    Args:
        country: Country name (e.g., 'India', 'Thailand'). Must not be None.

    Returns:
        Module object with all system prompt functions

    Raises:
        ValueError: If country is None or empty
        ImportError: If country prompts don't exist and no fallback is available

    Example:
        >>> sys_prompts = get_system_prompts('India')
        >>> prompt = sys_prompts.code_generator_system(...)
    """
    if not country:
        raise ValueError(
            f"Country is required for prompt selection. "
            f"Supported: {SUPPORTED_COUNTRIES}"
        )

    # Normalize: match case-insensitively, then use canonical casing from SUPPORTED_COUNTRIES
    country_input = str(country).strip()
    matched = next((c for c in SUPPORTED_COUNTRIES if c.lower() == country_input.lower()), None)
    if not matched:
        raise ValueError(
            f"Country '{country_input}' is not supported. "
            f"Available: {SUPPORTED_COUNTRIES}"
        )
    country = matched  # use exact canonical casing (e.g. 'FGM', not 'Fgm')

    # Check cache
    if country in _system_prompts_cache:
        return _system_prompts_cache[country]

    # Load module
    module_path = f"prompts.{country}.system_prompts"
    module = importlib.import_module(module_path)
    _system_prompts_cache[country] = module
    _logger.info(f"Loaded system prompts for country: {country}")
    return module


def get_user_prompts(country: str):
    """
    Load user_prompts module for the specified country.

    Args:
        country: Country name (e.g., 'India', 'Thailand'). Must not be None.

    Returns:
        Module object with all user prompt functions

    Raises:
        ValueError: If country is None or empty
        ImportError: If country prompts don't exist and no fallback is available

    Example:
        >>> user_prompts = get_user_prompts('Thailand')
        >>> prompt = user_prompts.build_code_generation_prompt(...)
    """
    if not country:
        raise ValueError(
            f"Country is required for prompt selection. "
            f"Supported: {SUPPORTED_COUNTRIES}"
        )

    # Normalize: match case-insensitively, then use canonical casing from SUPPORTED_COUNTRIES
    country_input = str(country).strip()
    matched = next((c for c in SUPPORTED_COUNTRIES if c.lower() == country_input.lower()), None)
    if not matched:
        raise ValueError(
            f"Country '{country_input}' is not supported. "
            f"Available: {SUPPORTED_COUNTRIES}"
        )
    country = matched  # use exact canonical casing (e.g. 'FGM', not 'Fgm')

    # Check cache
    if country in _user_prompts_cache:
        return _user_prompts_cache[country]

    # Load module
    module_path = f"prompts.{country}.user_prompts"
    module = importlib.import_module(module_path)
    _user_prompts_cache[country] = module
    _logger.info(f"Loaded user prompts for country: {country}")
    return module


def clear_cache():
    """Clear the prompt module cache (useful for testing or hot-reload)."""
    global _system_prompts_cache, _user_prompts_cache
    _system_prompts_cache.clear()
    _user_prompts_cache.clear()
    _logger.info("Cleared prompt module cache")
