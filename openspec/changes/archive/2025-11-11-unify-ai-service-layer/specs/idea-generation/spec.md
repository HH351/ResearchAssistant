# Specification: Brainstorming/Idea Generation with Mock Service Layer

## Capability Overview

Standardizes the brainstorming/idea generation functionality to use the unified AI service layer, maintaining the current mock data behavior while establishing a clean interface for future real LLM API integration.

## MODIFIED Requirements

### Requirement: Refactor idea generation to use mock service layer

The `POST /ideas/generate` endpoint MUST use `LLMService` with mock data implementation, maintaining identical behavior to current static mock data.

#### Scenario: Generate mock ideas through service layer

**GIVEN** a list of selected paper IDs and optional research interests
**WHEN** calling the `/ideas/generate` endpoint
**THEN** the system MUST:
  - Accept `AIIdeaRequest` schema (papers, research_interests)
  - Call `llm_service.generate_research_ideas(papers, research_interests)`
  - Return 3 mock ideas with identical structure to current implementation:
    ```json
    {
      "title": "基于多模态学习的论文理解系统",
      "description": "结合视觉和文本信息，使用多模态Transformer架构...",
      "methodology": "1. 使用LayoutLM提取文档结构\n2. 融合图像编码器处理图表...",
      "novelty_score": 4,
      "feasibility_score": 3
    }
    ```
  - Include message field: "这是示例Idea。实际部署中，此处会调用LLM API..."
  - Maintain identical response format and field structure
  - **Note**: Actual LLM API call logic implemented as placeholder for future integration

#### Scenario: Validate input paper list

**GIVEN** an idea generation request
**WHEN** validating the input
**THEN** the system MUST:
  - Verify papers array is not empty
  - Verify paper IDs exist in database
  - Limit to first 10 paper IDs (to match current mock behavior)
  - Return HTTP 400 if validation fails with user-friendly message
  - Log validation events at INFO level

#### Scenario: Handle mock service errors

**GIVEN** the mock idea generation service
**WHEN** unexpected errors occur during processing
**THEN** the system MUST:
  - Return HTTP 500 with message "生成想法失败: {error_message}"
  - Log error details at WARNING level
  - Maintain same error handling pattern as current implementation

### Requirement: Implement LLMService mock generation method

The system MUST provide a `generate_research_ideas` method in `LLMService` that returns mock data, not actual LLM API calls.

#### Scenario: Generate structured mock ideas

**GIVEN** a list of papers and research interests
**WHEN** calling `llm_service.generate_research_ideas(papers, research_interests)`
**THEN** the system MUST:
  - Return hardcoded array of 3 mock ideas (same data as current implementation)
  - Include metadata: title, description, methodology
  - Include scoring: novelty_score and feasibility_score (1-5 scale)
  - Log mock generation at DEBUG level: "Generating mock ideas for {paper_count} papers"
  - Accept parameters for future real API integration but ignore them for now

#### Scenario: Validate method parameters for future integration

**GIVEN** the mock implementation
**WHEN** defining `generate_research_ideas` method signature
**THEN** the system MUST:
  - Use signature: `generate_research_ideas(papers: List[PaperContext], research_interests: str) -> List[ResearchIdea]`
  - Define `PaperContext` type (paper_id, title, abstract)
  - Define `ResearchIdea` type (title, description, methodology, novelty_score, feasibility_score)
  - Document that parameters are for future real LLM integration
  - Include TODO comments indicating where real API call will be inserted

### Requirement: Update novelty check to use SearchService with mock data

The novelty check feature MUST use the unified service layer, but maintain current Semantic Scholar API call behavior (actual API call, not mock).

#### Scenario: Check idea novelty via SearchService

**GIVEN** an idea title to check for novelty
**WHEN** calling the `/ideas/novelty-check` endpoint
**THEN** the system MUST:
  - Call `search_service.search_papers(idea_title, limit=10, offset=0)`
  - Count number of similar papers returned from Semantic Scholar API
  - Calculate novelty_score using existing algorithm
  - Format similar papers for response
  - Maintain identical response format and behavior

### Requirement: Refactor idea router dependencies

The `idea_router.py` MUST use the unified service layer for consistent dependency injection pattern.

#### Scenario: Inject LLMService dependency

**GIVEN** the `idea_router.py` module
**WHEN** handling generation requests
**THEN** the system MUST:
  - Use `Depends(get_llm_service)` for dependency injection
  - Add `llm_service: LLMService` parameter to endpoint function
  - Call `llm_service.generate_research_ideas(...)` instead of returning static array
  - Remove direct access to mock data (move mock data to LLMService)

#### Scenario: Inject SearchService dependency

**GIVEN** the novelty-check endpoint
**WHEN** refactoring
**THEN** the system MUST:
  - Use `Depends(get_search_service)` instead of direct httpx
  - Remove direct HTTP client code from router
  - Handle errors through service layer

### Requirement: Maintain brainstorming API compatibility

All brainstorming endpoints MUST maintain 100% backward compatibility with existing mock data behavior.

#### Scenario: Preserve request format

**GIVEN** the current frontend makes requests with specific fields
**WHEN** the backend is refactored
**THEN** the system MUST:
  - Accept identical request format (papers array, research_interests string)
  - Use same `AIIdeaRequest` Pydantic model
  - Not require any frontend code changes

#### Scenario: Preserve response format for generate

**GIVEN** the current frontend expects response format:
```json
{
  "data": {
    "ideas": [...],
    "message": "这是示例Idea。实际部署中..."
  }
}
```
**WHEN** backend is refactored to use LLMService
**THEN** the system MUST:
  - Return identical response format
  - Include all existing fields
  - Maintain same HTTP status codes
  - Keep mock message explaining this is example data

### Requirement: Document mock limitation clearly

The system MUST clearly document that current implementation uses mock data, not real LLM.

#### Scenario: Add clear documentation

**GIVEN** the LLMService implementation
**WHEN** viewing code or generated API docs
**THEN** the system MUST:
  - Include docstring: "Generate mock research ideas. Returns hardcoded examples for demo purposes."
  - Add code comment: "TODO: Replace with actual LLM API call when external service is ready"
  - Provide inline documentation on how to enable real API integration
  - Log INFO message: "Using mock idea generation (not calling LLM API)"

## Cross-References

- **Depends on**: `service-client` capability
- **Related to**: `search-integration`, `mindmap-integration` capabilities

## Notes

**Important Clarification**: This specification maintains the current mock data behavior. The "LLMService" name reflects future intent, but the implementation returns hardcoded mock data, not actual LLM API calls. The architecture is designed for easy future replacement: simply swap the mock implementation in `LLMService.generate_research_ideas()` with real API call logic.
