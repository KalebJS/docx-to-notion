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
            
            # Flatten deeply nested lists (Notion only supports 2 levels)
            blocks = self._flatten_nested_lists(blocks)
            
            # Post-process blocks to fix API limitations
            blocks = self._post_process_blocks(blocks)
            
            # Validate the generated blocks
            if not self.validate_blocks(blocks):
                logger.warning("Block validation found issues, but continuing with generated blocks")
            
            logger.info(f"Successfully transformed markdown to {len(blocks)} Notion blocks")
            return blocks
            
        except KeyError as e:
            # Known issue with md2notionpage library when parsing certain list structures
            if 'numbered_list_item' in str(e) or 'bulleted_list_item' in str(e):
                logger.warning(f"md2notionpage library bug with list parsing: {str(e)}")
                logger.warning("Attempting fallback: creating simple paragraph blocks")
                return self._create_fallback_blocks(markdown)
            else:
                error_msg = f"Failed to transform markdown to Notion blocks: {str(e)}"
                logger.error(error_msg, exc_info=True)
                return self._create_fallback_blocks(markdown)
        
        except IndexError as e:
            # Known issue with md2notionpage library when parsing tables
            logger.warning(f"md2notionpage library bug with table parsing: {str(e)}")
            logger.warning("Attempting fallback: creating simple paragraph blocks")
            return self._create_fallback_blocks(markdown)
            
        except Exception as e:
            error_msg = f"Failed to transform markdown to Notion blocks: {str(e)}"
            logger.error(error_msg, exc_info=True)
            return self._create_fallback_blocks(markdown)
    
    def _flatten_nested_lists(self, blocks: list[dict[str, Any]], current_depth: int = 0) -> list[dict[str, Any]]:
        """Flatten deeply nested lists to respect Notion's 2-level nesting limit.
        
        Notion API only supports 2 levels of list nesting:
        - Level 0: Top-level list items
        - Level 1: Children of top-level items (depth 1)
        - Level 2+: NOT SUPPORTED - must be removed
        
        This method removes children from blocks at depth 1 or deeper.
        
        Args:
            blocks: List of block dictionaries
            current_depth: Current nesting depth (used for recursion)
            
        Returns:
            Flattened list of blocks
        """
        flattened = []
        
        for block in blocks:
            if not isinstance(block, dict):
                flattened.append(block)
                continue
            
            block_type = block.get('type')
            
            # Handle list items
            if block_type in ['numbered_list_item', 'bulleted_list_item']:
                content = block.get(block_type, {})
                children = content.get('children', [])
                
                # If we're at depth 1 or more, remove all children (they would be depth 2+)
                if current_depth >= 1 and children:
                    logger.warning(f"Removing {len(children)} children from list item at depth {current_depth} (would exceed Notion's 2-level limit)")
                    # Remove children from this block
                    new_content = {k: v for k, v in content.items() if k != 'children'}
                    new_block = {
                        'object': block.get('object', 'block'),
                        'type': block_type,
                        block_type: new_content
                    }
                    flattened.append(new_block)
                
                elif children:
                    # At depth 0, we can have children (they'll be depth 1)
                    # But recursively process to remove any grandchildren
                    flattened_children = self._flatten_nested_lists(children, current_depth + 1)
                    new_content = {**content, 'children': flattened_children}
                    new_block = {
                        'object': block.get('object', 'block'),
                        'type': block_type,
                        block_type: new_content
                    }
                    flattened.append(new_block)
                else:
                    # No children, keep as-is
                    flattened.append(block)
            else:
                # Non-list block, keep as-is
                flattened.append(block)
        
        return flattened
    
    def _create_fallback_blocks(self, markdown: str) -> list[dict[str, Any]]:
        """Create simple paragraph blocks as fallback when parsing fails.
        
        This method creates basic Notion paragraph blocks from markdown text,
        splitting on double newlines to preserve some structure.
        
        Args:
            markdown: Markdown text to convert
            
        Returns:
            List of simple paragraph blocks
        """
        logger.info("Creating fallback paragraph blocks from markdown")
        
        # Split markdown into paragraphs (double newline separated)
        paragraphs = [p.strip() for p in markdown.split('\n\n') if p.strip()]
        
        blocks = []
        for para in paragraphs:
            # Create a simple paragraph block
            block = {
                'object': 'block',
                'type': 'paragraph',
                'paragraph': {
                    'rich_text': [
                        {
                            'type': 'text',
                            'text': {
                                'content': para[:2000]  # Notion limit: 2000 chars per text object
                            }
                        }
                    ]
                }
            }
            blocks.append(block)
        
        logger.info(f"Created {len(blocks)} fallback paragraph blocks")
        return blocks
    
    def _post_process_blocks(self, blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Post-process blocks to fix Notion API limitations.
        
        Handles:
        - Rich text arrays exceeding 100 elements (splits into multiple blocks)
        - Invalid image URLs (filters them out)
        
        Args:
            blocks: List of block dictionaries
            
        Returns:
            Processed list of blocks
        """
        processed_blocks = []
        
        for block in blocks:
            if not isinstance(block, dict):
                processed_blocks.append(block)
                continue
            
            block_type = block.get('type')
            
            # Filter out image blocks with invalid URLs
            if block_type == 'image':
                image_data = block.get('image', {})
                if image_data.get('type') == 'external':
                    url = image_data.get('external', {}).get('url', '')
                    # Check if URL is a placeholder (starts with '[Image:')
                    if url.startswith('[Image:'):
                        logger.warning(f"Skipping image block with invalid URL: {url}")
                        continue
            
            # Handle rich_text arrays that exceed 100 elements
            if block_type in ['paragraph', 'heading_1', 'heading_2', 'heading_3', 
                             'bulleted_list_item', 'numbered_list_item', 'code']:
                content = block.get(block_type, {})
                rich_text = content.get('rich_text', [])
                
                # Notion API limit: max 100 rich_text elements per block
                if len(rich_text) > 100:
                    logger.warning(f"Block has {len(rich_text)} rich_text elements, splitting into multiple blocks")
                    
                    # Split into chunks of 100
                    for i in range(0, len(rich_text), 100):
                        chunk = rich_text[i:i + 100]
                        new_block = {
                            'object': block.get('object', 'block'),
                            'type': block_type,
                            block_type: {
                                **content,
                                'rich_text': chunk
                            }
                        }
                        processed_blocks.append(new_block)
                    continue
            
            # Keep block as-is if no processing needed
            processed_blocks.append(block)
        
        if len(processed_blocks) != len(blocks):
            logger.info(f"Post-processing: {len(blocks)} blocks -> {len(processed_blocks)} blocks")
        
        return processed_blocks
    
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
