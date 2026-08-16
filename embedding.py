import structlog
from sentence_transformers import SentenceTransformer

from config import settings

logger = structlog.get_logger(__name__)

# Lazy initialization of the embedding model
_model = None

def _get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        logger.info("Loading embedding model", model_name=settings.embedding_model)
        _model = SentenceTransformer(settings.embedding_model)
    return _model

def generate_embedding(text: str) -> list[float]:
    """
    Generates an embedding vector for the given text.
    Validates that the output dimension matches settings.embedding_dimensions.
    """
    model = _get_model()
    # SentenceTransformer.encode returns a numpy array by default
    embedding = model.encode(text).tolist()
    
    if len(embedding) != settings.embedding_dimensions:
        raise ValueError(
            f"Embedding dimension mismatch. Expected {settings.embedding_dimensions}, "
            f"got {len(embedding)}."
        )
        
    return embedding
