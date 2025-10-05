"""Service for converting DOCX files to PDF format for AI visual analysis."""

import logging
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

logger = logging.getLogger(__name__)


class DocxToPdfConverter:
    """Converts DOCX files to PDF format for visual analysis by AI.
    
    Uses LibreOffice (soffice) for cross-platform DOCX to PDF conversion.
    Creates temporary PDF files in the system temp directory that should be
    cleaned up after use.
    
    Requirements:
        - LibreOffice must be installed on the system
        - macOS: brew install --cask libreoffice
        - Linux: apt-get install libreoffice or yum install libreoffice
        - Windows: Download from libreoffice.org
    """

    def __init__(self):
        """Initialize the DOCX to PDF converter."""
        self._soffice_path = self._find_soffice()
        if self._soffice_path:
            logger.debug(f"DocxToPdfConverter initialized with LibreOffice at: {self._soffice_path}")
        else:
            logger.warning("LibreOffice (soffice) not found. PDF conversion will fail.")

    def _find_soffice(self) -> str | None:
        """Find the soffice executable on the system.
        
        Returns:
            Path to soffice executable, or None if not found
        """
        # Try common locations
        common_paths = [
            "/Applications/LibreOffice.app/Contents/MacOS/soffice",  # macOS
            "/usr/bin/soffice",  # Linux
            "/usr/local/bin/soffice",  # Linux alternative
        ]
        
        for path in common_paths:
            if os.path.exists(path):
                return path
        
        # Try using 'which' command
        soffice_path = shutil.which("soffice")
        if soffice_path:
            return soffice_path
        
        return None

    def convert(self, docx_path: str) -> str | None:
        """Convert DOCX file to PDF using LibreOffice.
        
        Creates a temporary PDF file in the system temp directory. The caller
        is responsible for cleaning up the PDF file using the cleanup() method.
        
        Args:
            docx_path: Path to the DOCX file to convert
            
        Returns:
            Path to temporary PDF file, or None if conversion fails
        """
        try:
            # Validate input file exists
            if not os.path.exists(docx_path):
                logger.warning(f"DOCX file not found: {docx_path}")
                return None
            
            # Check if LibreOffice is available
            if not self._soffice_path:
                logger.warning("LibreOffice not found. Install with: brew install --cask libreoffice (macOS)")
                return None
            
            # Create temporary directory for output
            temp_dir = tempfile.mkdtemp()
            
            logger.debug(f"Converting DOCX to PDF: {docx_path}")
            
            # Run LibreOffice conversion
            # --headless: run without GUI
            # --convert-to pdf: output format
            # --outdir: output directory
            cmd = [
                self._soffice_path,
                "--headless",
                "--convert-to",
                "pdf",
                "--outdir",
                temp_dir,
                docx_path
            ]
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30
            )
            
            if result.returncode != 0:
                logger.warning(f"LibreOffice conversion failed: {result.stderr}")
                shutil.rmtree(temp_dir, ignore_errors=True)
                return None
            
            # Find the generated PDF
            docx_filename = Path(docx_path).stem
            pdf_path = os.path.join(temp_dir, f"{docx_filename}.pdf")
            
            # Verify PDF was created
            if not os.path.exists(pdf_path):
                # Try listing directory to see what was actually created
                logger.debug(f"PDF not found at expected path: {pdf_path}")
                logger.debug(f"Files in temp dir: {os.listdir(temp_dir)}")
                
                # Try to find any PDF in the temp directory
                for filename in os.listdir(temp_dir):
                    if filename.endswith('.pdf'):
                        pdf_path = os.path.join(temp_dir, filename)
                        logger.debug(f"Found PDF with different name: {pdf_path}")
                        break
                else:
                    logger.warning(f"PDF conversion completed but no PDF file found in {temp_dir}")
                    shutil.rmtree(temp_dir, ignore_errors=True)
                    return None
            
            logger.info(f"Successfully converted DOCX to PDF: {docx_filename}")
            return pdf_path
            
        except subprocess.TimeoutExpired:
            logger.warning(f"PDF conversion timed out: {docx_path}")
            return None
        except Exception as e:
            logger.warning(f"Failed to convert DOCX to PDF: {docx_path}. Error: {e}")
            return None

    def cleanup(self, pdf_path: str) -> None:
        """Remove temporary PDF file and its directory.
        
        Safely removes the temporary PDF file and directory created during conversion.
        Does not raise exceptions if the file doesn't exist or cannot be removed.
        
        Args:
            pdf_path: Path to PDF file to remove
        """
        try:
            if pdf_path and os.path.exists(pdf_path):
                # Remove the entire temp directory
                temp_dir = os.path.dirname(pdf_path)
                shutil.rmtree(temp_dir, ignore_errors=True)
                logger.debug(f"Cleaned up temporary PDF directory: {temp_dir}")
            else:
                logger.debug(f"PDF file not found for cleanup: {pdf_path}")
        except Exception as e:
            logger.warning(f"Failed to cleanup PDF file: {pdf_path}. Error: {e}")
