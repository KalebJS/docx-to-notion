# PDF to Image Conversion Fix

## Problem

AI optimization was failing with error:
```
BadRequestError: Error code: 400 - {'error': {'message': 'Failed to extract 1 image(s).', 'code': 400}}
```

The root cause was that Google Gemini cannot process PDF files directly as base64-encoded data. The API expects individual page images (PNG/JPEG), not raw PDF files.

## Solution

Modified the LangChain client to convert PDF pages to PNG images before sending to the AI:

### Code Changes

**`src/docx_to_notion/services/langchain_client.py`**
- Added `pdf2image` library import with availability check
- Created `_convert_pdf_to_images()` method to convert PDF pages to PNG
- Modified `optimize_markdown()` to send PNG images instead of raw PDF
- Limits to first 5 pages for API efficiency
- Uses 150 DPI for good quality without excessive data

**Key improvements:**
- Multimodal AI now receives actual images it can process
- Each PDF page becomes a separate PNG image in the request
- Proper error handling with graceful fallback

### Dependency Changes

**`pyproject.toml`**
- Added `pdf2image>=1.16.0` to dependencies

**System Requirements**
- Added Poppler as a system requirement (pdf2image depends on it)

### Documentation Updates

**`.kiro/steering/tech.md`**
- Added Poppler to System Requirements section
- Added `pdf2image` to Core Dependencies list
- Included installation instructions for all platforms

**`.kiro/steering/product.md`**
- Updated AI Optimization requirements to include both LibreOffice and Poppler

**`README.md`**
- Added Poppler to Prerequisites section
- Updated AI Optimization setup to include Poppler installation
- Added troubleshooting section for pdf2image/Poppler issues
- Included verification commands

## System Requirements

### LibreOffice (DOCX → PDF)
```bash
# macOS
brew install --cask libreoffice

# Linux
apt-get install libreoffice
```

### Poppler (PDF → Images)
```bash
# macOS
brew install poppler

# Linux
apt-get install poppler-utils
```

## How It Works Now

1. **DOCX to PDF**: LibreOffice converts DOCX to PDF (visual reference)
2. **PDF to Images**: pdf2image (using Poppler) converts PDF pages to PNG images
3. **AI Analysis**: Google Gemini receives markdown text + PNG images
4. **Optimization**: AI returns improved markdown based on both text and visual context
5. **Fallback**: If any step fails, original markdown is used (no migration failures)

## Testing Results

Tested with `/Users/kalebsmith/Downloads/church stuff/Cleaning checklist.docx`:

**Before fix:**
```
BadRequestError: Failed to extract 1 image(s)
```

**After fix:**
```
✓ Success! Optimized markdown length: 1652
Changes detected!
```

**AI Improvements Observed:**
- Changed bold title to proper heading (`# Chapel Cleaning Checklist`)
- Added emojis for visual appeal (🧼, 🚻)
- Converted bullet points to checkboxes (`- [ ]`)
- Better heading structure (`##` for sections)
- Cleaner overall formatting

## Performance Impact

- PDF to images conversion: ~1-2 seconds
- Image encoding: ~0.5 seconds
- Total overhead: ~1.5-2.5 seconds per document (in addition to existing AI time)

## Next Steps

Users should:
1. Install both LibreOffice and Poppler
2. Verify installations with `soffice --version` and `pdftoppm -v`
3. Run `uv pip install -e .` to get the updated dependencies
4. Test AI optimization with a sample document
5. Check logs to confirm PDF → image conversion is working
