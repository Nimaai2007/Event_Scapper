import pytest
from unittest.mock import patch, MagicMock
from PIL import Image
import io

from poster_handler import download_and_validate

@pytest.mark.asyncio
async def test_download_and_validate_rejects_small_image():
    # Create a 10x10 tiny image
    img = Image.new('RGB', (10, 10), color = 'red')
    img_bytes = io.BytesIO()
    img.save(img_bytes, format='JPEG')
    
    with patch("poster_handler.httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_response = MagicMock()
        mock_response.content = img_bytes.getvalue()
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response
        
        result = await download_and_validate("http://example.com/small.jpg")
        # Should be rejected because it's < 300x300
        assert result is None

@pytest.mark.asyncio
async def test_download_and_validate_accepts_large_image():
    # Create a 500x500 image
    img = Image.new('RGB', (500, 500), color = 'blue')
    img_bytes = io.BytesIO()
    img.save(img_bytes, format='JPEG')
    
    with patch("poster_handler.httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_response = MagicMock()
        mock_response.content = img_bytes.getvalue()
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response
        
        result = await download_and_validate("http://example.com/large.jpg")
        # Should be accepted
        assert result is not None
