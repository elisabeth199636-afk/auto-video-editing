"""Optional Doubao Seed TTS 3.0. Importing this package never makes a request."""
from .client import Settings, TTSClient, TTSError
from .workflow import synthesize_or_fallback

__all__ = ['Settings', 'TTSClient', 'TTSError', 'synthesize_or_fallback']
