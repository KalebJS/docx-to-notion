# AI Markdown Optimization - Formatting Improvements

## Problem

The AI optimization was not preserving markdown formatting properly. Documents were being converted with:
- Plain text instead of **bold** formatting
- Plain text instead of *italic* formatting  
- Raw `>` characters instead of proper blockquotes
- Raw `---` text instead of horizontal rules
- Missing code formatting with backticks

Example issue: "**Stephen and Sandra Covey:**" was appearing as plain text instead of bold.

## Root Cause

The system prompt in `LangChainClient` was too vague about markdown formatting. It mentioned "converting visual emphasis to markdown formatting" but didn't explicitly instruct the AI to:
1. Use proper markdown syntax characters
2. Look at the PDF to identify which text should be formatted
3. Preserve ALL formatting from the original document

## Solution

Updated the `SYSTEM_PROMPT` in `src/docx_to_notion/services/langchain_client.py` to be much more explicit:

### Key Changes

1. **Explicit formatting rules** - Added a "CRITICAL FORMATTING RULES" section with examples:
   - `**Bold text**: Use **double asterisks**`
   - `*Italic text*: Use *single asterisks*`
   - `` `Code/monospace`: Use `backticks` ``
   - `Blockquotes: Use > at the start of lines`
   - And more...

2. **Visual analysis emphasis** - Added instructions to "Look at the PDF images carefully to identify" what needs formatting

3. **Syntax requirement** - Made it clear: "The markdown you return MUST use proper markdown syntax so Notion can render it correctly. Do NOT just output plain text"

4. **Examples in context** - Showed the AI what proper markdown looks like inline with the instructions

## Testing Recommendations

To verify the improvements work:

1. **Test with the problematic document** - Re-run the migration on "What to say during a prayer.docx" and verify:
   - Bold text appears bold in Notion
   - Italic text appears italic
   - Blockquotes render as quote blocks (not plain text with >)
   - Horizontal rules appear as dividers

2. **Test with various formatting** - Try documents with:
   - Mixed bold and italic
   - Code blocks and inline code
   - Tables
   - Nested lists
   - Callouts/highlights

3. **Compare before/after** - Run the same document through:
   - Without AI optimization (`--enable-ai-optimization` flag off)
   - With AI optimization (flag on)
   - Compare the Notion output to see if AI version is better

## Expected Behavior

After this change, the AI should:
- Preserve all bold, italic, and other formatting from the original DOCX
- Use proper markdown syntax that Notion can render
- Look at the PDF images to identify what needs formatting
- Return markdown that looks good in Notion, not just plain text

## Fallback Safety

The graceful fallback system is still in place:
- If AI optimization fails for any reason, the original markdown is used
- No migration failures due to AI issues
- Logs will show when fallback occurs

## Cost/Performance Impact

No change to cost or performance - same API calls, just better instructions.
