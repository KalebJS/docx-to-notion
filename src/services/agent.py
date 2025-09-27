from langchain.prompts import ChatPromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.runnables import Runnable
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent
from pydantic import BaseModel, SecretStr


class ResultBody(BaseModel):
    success: bool
    notion_page_id: str
    processing_errors: str


system_prompt = """
You are tasked with converting a Microsoft Word document to a Notion page while preserving its structure and content.

**Document to Process:**
- File Path: {file_path}
- Target Parent Page ID: {parent_notion_id}

**Your Task:**
1. Use the Word MCP tools to extract the complete content from the DOCX file at '{file_path}'
2. Analyze the document structure including:
- Headings and their hierarchy levels
- Paragraphs and text formatting
- Lists (bulleted and numbered)
- Tables if present
- Any embedded images or media
3. Use the Notion MCP tools to create a new page under the parent page ID '{parent_notion_id}'
4. Map the document elements to appropriate Notion blocks:
- Document title → Page title
- Headings → Heading blocks (H1, H2, H3)
- Paragraphs → Paragraph blocks
- Lists → Bulleted list or numbered list blocks
- Tables → Table blocks
- Images → Image blocks (if supported)

**Important Guidelines:**
- Preserve the original document hierarchy and structure
- Maintain text formatting where possible (bold, italic, etc.)
- Use appropriate Notion block types for each content element
- Ensure the page title reflects the document name or first heading
- Handle any errors gracefully and report specific issues

**Expected Output:**
- Return the Notion page ID of the successfully created page
- If processing fails, provide a clear error message explaining what went wrong
- Ensure all content from the original document is transferred accurately

**Output Format:**
{formatting_instructions}

Please proceed with processing the document using the available MCP tools.
"""

AgentChain = Runnable[dict[str, str], ResultBody]


async def create_agent(mcp_client_manager: MultiServerMCPClient, api_key: str, base_url: str) -> AgentChain:
    llm = ChatOpenAI(
        api_key=SecretStr(api_key),
        base_url=base_url,
        model="google/gemini-2.5-flash",
    )

    tools = await mcp_client_manager.get_tools()
    agent = create_react_agent(model=llm, tools=tools)

    formatting_instructions = ResultBody.model_json_schema()
    prompt_template = ChatPromptTemplate(
        [("human", system_prompt)],
        partial_variables={"formatting_instructions": formatting_instructions},
        input_variables=["file_path", "parent_notion_id"],
    )

    parser = PydanticOutputParser(pydantic_object=ResultBody)

    chain = prompt_template | agent | parser

    return chain
