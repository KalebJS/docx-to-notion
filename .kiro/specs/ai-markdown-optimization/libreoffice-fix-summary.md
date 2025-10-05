# LibreOffice PDF Conversion Fix

## Problem

The AI markdown optimization feature was failing because PDF conversion was not working. The logs showed:
- `[INFO] PDF conversion failed, using original markdown`
- `[WARNING] AI optimization fallback for [filename]: Optimization returned original markdown`

The root cause was that the `docx2pdf` Python library doesn't work reliably on macOS/Linux - it relies on Microsoft Word COM automation which is Windows-only.

## Solution

Replaced `docx2pdf` with direct LibreOffice integration:

### Code Changes

**`src/docx_to_notion/services/docx_to_pdf_converter.py`**
- Removed dependency on `docx2pdf` library
- Added LibreOffice (soffice) detection with common path checking
- Implemented subprocess-based conversion using LibreOffice's headless mode
- Added proper temp directory management (creates temp dir, cleans up entire dir)
- Improved error handling and logging

**Key improvements:**
- Cross-platform support (macOS, Linux, Windows)
- More reliable conversion
- Better error messages
- Proper cleanup of temporary files

### Dependency Changes

**`pyproject.toml`**
- Removed `docx2pdf>=0.1.8` from dependencies
- LibreOffice is now a system requirement (not a Python package)

### Documentation Updates

**`.kiro/steering/tech.md`**
- Added "System Requirements" section with LibreOffice installation instructions
- Removed `docx2pdf` from Core Dependencies list
- Added note about graceful fallback if LibreOffice is not installed

**`.kiro/steering/product.md`**
- Added LibreOffice requirement to AI Optimization section
- Included installation instructions for all platforms

**`README.md`**
- Added LibreOffice to Prerequisites section
- Added "Install LibreOffice" as step 1 in AI Optimization setup
- Added troubleshooting section for LibreOffice-related issues
- Included verification commands for checking installation

## System Requirements

LibreOffice must be installed on the system for AI optimization to work:

### Installation

```bash
# macOS
brew install --cask libreoffice

# Ubuntu/Debian
sudo apt-get install libreoffice

# Fedora/RHEL
sudo yum install libreoffice

# Windows
# Download from https://www.libreoffice.org/
```

### Verification

```bash
# macOS
/Applications/LibreOffice.app/Contents/MacOS/soffice --version

# Linux
soffice --version
```

## Behavior

### When LibreOffice is Installed
- PDF conversion works correctly
- AI receives both markdown text and PDF visual analysis
- Full multimodal optimization

### When LibreOffice is NOT Installed
- Warning logged: "LibreOffice not found"
- PDF conversion returns `None`
- AI optimization falls back to text-only analysis
- Migration continues successfully (graceful degradation)

## Testing

Tested with the file `/Users/kalebsmith/Downloads/church stuff/Cleaning checklist.docx`:

**Before fix:**
```
PDF conversion completed but file not found
```

**After fix:**
```
✓ Success! PDF created at: /var/folders/.../Cleaning checklist.pdf
  PDF size: 24124 bytes
✓ Cleanup complete
```

## Next Steps

Users should:
1. Install LibreOffice using the instructions in the README
2. Verify installation with `soffice --version`
3. Run migration with AI optimization enabled
4. Check logs to confirm PDF conversion is working
