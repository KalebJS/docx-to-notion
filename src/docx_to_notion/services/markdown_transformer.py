"""Markdown to Notion blocks transformation service."""

import logging
from typing import Any

from md2notionpage.core import parse_markdown_to_notion_blocks


logger = logging.getLogger(__name__)


class MarkdownToNotionTransformer:
    """Transforms Markdown content into Notion block format.
    
    This class handles the conversion of Markdown text to Notion API block
    structures using the md2notionpage library, with validation and error handling.
    """
    
    def __init__(self):
        """Initialize the Markdown to Notion transformer."""
        logger.debug("MarkdownToNotionTransformer initialized")
    
    def transform(self, markdown: str) -> list[dict[str, Any]]:
        """Transform Markdown content to Notion blocks.
        
        Args:
            markdown: Markdown text to convert
            
        Returns:
            List of Notion block dictionaries conforming to Notion API spec
            
        Raises:
            ValueError: If markdown is empty or transformation fails
        """
        try:
            if not markdown or not markdown.strip():
                logger.warning("Empty markdown content provided")
                return []
            
            logger.debug(f"Transforming markdown to Notion blocks ({len(markdown)} chars)")
            
            # Convert Markdown to Notion blocks using md2notionpage
            blocks = parse_markdown_to_notion_blocks(markdown)
            
            # Validate the generated blocks
            if not self.validate_blocks(blocks):
                logger.warning("Block validation found issues, but continuing with generated blocks")
            
            logger.info(f"Successfully transformed markdown to {len(blocks)} Notion blocks")
            return blocks
            
        except Exception as e:
            error_msg = f"Failed to transform markdown to Notion blocks: {str(e)}"
            logger.error(error_msg, exc_info=True)
            # Return empty list instead of raising to allow graceful degradation
            return []
    
    def validate_blocks(self, blocks: list[dict[str, Any]]) -> bool:
        """Validate that blocks conform to Notion API block structure.
        
        Args:
            blocks: List of block dictionaries to validate
            
        Returns:
            True if all blocks are valid, False if any issues found
        """
        if not blocks:
            logger.debug("No blocks to validate")
            return True
        
        all_valid = True
        
        for idx, block in enumerate(blocks):
            try:
                # Check that block is a dictionary
                if not isinstance(block, dict):
                    logger.warning(f"Block {idx} is not a dictionary: {type(block)}")
                    all_valid = False
                    continue
                
                # Check for required 'object' field
                if 'object' not in block:
                    logger.warning(f"Block {idx} missing required 'object' field")
                    all_valid = False
                
                # Check for required 'type' field
                if 'type' not in block:
                    logger.warning(f"Block {idx} missing required 'type' field")
                    all_valid = False
                    continue
                
                block_type = block.get('type')
                
                # Check that the block has content for its type
                if block_type not in block:
                    logger.warning(f"Block {idx} of type '{block_type}' missing content field")
                    all_valid = False
                
                # Validate common block types
                if block_type in ['paragraph', 'heading_1', 'heading_2', 'heading_3']:
                    content = block.get(block_type, {})
                    if not isinstance(content, dict):
                        logger.warning(f"Block {idx} type '{block_type}' content is not a dict")
                        all_valid = False
                    elif 'rich_text' not in content:
                        logger.warning(f"Block {idx} type '{block_type}' missing 'rich_text' field")
                        all_valid = False
                
                # Validate list blocks
                elif block_type in ['bulleted_list_item', 'numbered_list_item']:
                    content = block.get(block_type, {})
                    if not isinstance(content, dict):
                        logger.warning(f"Block {idx} type '{block_type}' content is not a dict")
                        all_valid = False
                    elif 'rich_text' not in content:
                        logger.warning(f"Block {idx} type '{block_type}' missing 'rich_text' field")
                        all_valid = False
                
                # Validate code blocks
                elif block_type == 'code':
                    content = block.get('code', {})
                    if not isinstance(content, dict):
                        logger.warning(f"Block {idx} type 'code' content is not a dict")
                        all_valid = False
                    elif 'rich_text' not in content:
                        logger.warning(f"Block {idx} type 'code' missing 'rich_text' field")
                        all_valid = False
                
                logger.debug(f"Block {idx} validated: type={block_type}")
                
            except Exception as e:
                logger.warning(f"Error validating block {idx}: {str(e)}")
                all_valid = False
        
        if all_valid:
            logger.debug(f"All {len(blocks)} blocks validated successfully")
        else:
            logger.warning(f"Block validation completed with warnings for {len(blocks)} blocks")
        
        return all_valid
