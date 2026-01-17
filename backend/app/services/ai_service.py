"""
AI Service for Inventory Categorization
Supports both Azure OpenAI and standard OpenAI with robust error handling
"""
import os
import json
import time
import logging
from typing import Dict, List, Optional, Any, TYPE_CHECKING
from dataclasses import dataclass
from enum import Enum
from openai import AzureOpenAI, OpenAI
from dotenv import load_dotenv
from ..config.categories_schema import get_category_list_for_prompt, validate_category

if TYPE_CHECKING:
    from sqlalchemy.orm import Session
    from ..services.settings_service import SettingsService

# Load environment variables
load_dotenv()


class Provider(Enum):
    AZURE = "azure"
    OPENAI = "openai"
    OLLAMA = "ollama"


@dataclass
class CategorizationResult:
    """Result of AI categorization"""
    category: str
    subcategory: str
    confidence: str
    reasoning: str
    tags: List[str]
    success: bool = True
    error: Optional[str] = None


@dataclass
class ParsedOrder:
    """Result of order text parsing"""
    import_metadata: Dict[str, Any]
    order: Dict[str, Any]
    items: List[Dict[str, Any]]
    success: bool = True
    error: Optional[str] = None
    error_type: Optional[str] = None
    diagnostics: Optional[Dict[str, Any]] = None


@dataclass
class ParsedAliExpressItem:
    """Result of AliExpress item parsing"""
    refined_title: str
    units_per_package: int
    total_units: int
    key_specs: Dict[str, str]
    description: str
    success: bool = True
    error: Optional[str] = None


# JSON schemas for structured output (Ollama)
CATEGORIZATION_SCHEMA = {
    "type": "json_schema",
    "json_schema": {
        "name": "item_categorization",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "category": {"type": "string"},
                "subcategory": {"type": "string"},
                "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
                "reasoning": {"type": "string"},
                "tags": {"type": "array", "items": {"type": "string"}}
            },
            "required": ["category", "subcategory", "confidence", "reasoning", "tags"],
            "additionalProperties": False
        }
    }
}

ORDER_PARSING_SCHEMA = {
    "type": "json_schema",
    "json_schema": {
        "name": "order_parsing",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "import_metadata": {
                    "type": "object",
                    "properties": {
                        "source": {"type": "string"},
                        "confidence": {"type": "string"}
                    },
                    "required": ["source", "confidence"],
                    "additionalProperties": True
                },
                "order": {
                    "type": "object",
                    "properties": {
                        "order_number": {"type": "string"},
                        "order_date": {"type": "string"},
                        "supplier": {"type": "string"},
                        "total_cost": {"type": "number"},
                        "currency": {"type": "string"}
                    },
                    "additionalProperties": True
                },
                "items": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "title": {"type": "string"},
                            "quantity": {"type": "integer"},
                            "price_per_unit": {"type": "number"},
                            "sku": {"type": "string"},
                            "attributes": {"type": "string"},
                            "ai_categorization": {
                                "type": "object",
                                "properties": {
                                    "category": {"type": "string"},
                                    "subcategory": {"type": "string"},
                                    "tags": {"type": "array", "items": {"type": "string"}},
                                    "suggested_location": {"type": "string"}
                                },
                                "required": ["category", "subcategory", "tags"],
                                "additionalProperties": False
                            }
                        },
                        "required": ["title", "quantity", "price_per_unit", "ai_categorization"],
                        "additionalProperties": True
                    }
                }
            },
            "required": ["import_metadata", "order", "items"],
            "additionalProperties": False
        }
    }
}

logger = logging.getLogger(__name__)


class AIService:
    """OpenAI-compatible AI service with error handling and retries"""

    def __init__(self, db: Optional['Session'] = None):
        """
        Initialize AI Service with database-first configuration

        Args:
            db: Optional database session. If provided, loads config from database
                with environment variable fallback. If None, loads from env only.
        """
        # Store database session for category lookups (Sprint 12)
        self.db = db

        # Load configuration from database or environment
        if db:
            print("✓ AI Service loading config from database")
            from ..services.settings_service import SettingsService
            settings_service = SettingsService(db)
            config = self._load_config_from_db(settings_service)
        else:
            print("⚠ AI Service loading config from environment (no DB)")
            config = self._load_config_from_env()

        # Apply configuration to instance
        self._apply_config(config)

        print(f"✓ AI Service initialized (Provider: {self.provider.value}, Model: {self.model})")

    def _load_config_from_db(self, settings: 'SettingsService') -> dict:
        """Load all AI configuration from database with environment fallback"""
        return {
            'provider': settings.get('OPENAI_PROVIDER', 'azure'),
            'azure_endpoint': settings.get('AZURE_OPENAI_ENDPOINT'),
            'azure_api_key': settings.get('AZURE_OPENAI_API_KEY'),
            'azure_deployment': settings.get('AZURE_OPENAI_DEPLOYMENT'),
            'azure_api_version': settings.get('AZURE_OPENAI_API_VERSION'),
            'openai_api_key': settings.get('OPENAI_API_KEY'),
            'openai_model': settings.get('OPENAI_MODEL', 'gpt-4o-mini'),
            'ollama_base_url': settings.get('OLLAMA_BASE_URL', 'http://localhost:11434/v1'),
            'ollama_model': settings.get('OLLAMA_MODEL', 'llama3:8b'),
            'max_retries': int(settings.get('AI_MAX_RETRIES', 3)),
            'retry_delay': int(settings.get('AI_RETRY_DELAY', 2)),
            'timeout': int(settings.get('AI_REQUEST_TIMEOUT', 30)),
            'max_tokens_categorization': int(settings.get('AI_MAX_TOKENS_CATEGORIZATION', 500)),
            'max_tokens_order_parsing': int(settings.get('AI_MAX_TOKENS_ORDER_PARSING', 16000)),
            'max_tokens_item_parsing': int(settings.get('AI_MAX_TOKENS_ITEM_PARSING', 500)),
            'temperature': float(settings.get('AI_TEMPERATURE', 0.0)),
        }

    def _load_config_from_env(self) -> dict:
        """Load all AI configuration from environment variables (fallback)"""
        return {
            'provider': os.getenv('OPENAI_PROVIDER', 'azure'),
            'azure_endpoint': os.getenv('AZURE_OPENAI_ENDPOINT'),
            'azure_api_key': os.getenv('AZURE_OPENAI_API_KEY'),
            'azure_deployment': os.getenv('AZURE_OPENAI_DEPLOYMENT'),
            'azure_api_version': os.getenv('AZURE_OPENAI_API_VERSION'),
            'openai_api_key': os.getenv('OPENAI_API_KEY'),
            'openai_model': os.getenv('OPENAI_MODEL', 'gpt-4o-mini'),
            'ollama_base_url': os.getenv('OLLAMA_BASE_URL', 'http://localhost:11434/v1'),
            'ollama_model': os.getenv('OLLAMA_MODEL', 'llama3:8b'),
            'max_retries': int(os.getenv('AI_MAX_RETRIES', 3)),
            'retry_delay': int(os.getenv('AI_RETRY_DELAY', 2)),
            'timeout': int(os.getenv('AI_REQUEST_TIMEOUT', 30)),
            'max_tokens_categorization': int(os.getenv('AI_MAX_TOKENS_CATEGORIZATION', 500)),
            'max_tokens_order_parsing': int(os.getenv('AI_MAX_TOKENS_ORDER_PARSING', 16000)),
            'max_tokens_item_parsing': int(os.getenv('AI_MAX_TOKENS_ITEM_PARSING', 500)),
            'temperature': float(os.getenv('AI_TEMPERATURE', 0.0)),
        }

    def _apply_config(self, config: dict):
        """Apply configuration dictionary to AIService instance"""
        # Set instance variables
        self.provider = Provider(config['provider'])
        self.max_retries = config['max_retries']
        self.retry_delay = config['retry_delay']
        self.timeout = config['timeout']
        self.max_tokens_categorization = config['max_tokens_categorization']
        self.max_tokens_order_parsing = config['max_tokens_order_parsing']
        self.max_tokens_item_parsing = config['max_tokens_item_parsing']
        self.temperature = config['temperature']

        # Initialize appropriate client based on provider
        if self.provider == Provider.AZURE:
            self.client = AzureOpenAI(
                api_version=config['azure_api_version'],
                azure_endpoint=config['azure_endpoint'],
                api_key=config['azure_api_key'],
                timeout=self.timeout
            )
            self.model = config['azure_deployment']
        elif self.provider == Provider.OLLAMA:
            self.client = OpenAI(
                base_url=config['ollama_base_url'],
                api_key="ollama",  # Ollama doesn't require API key
                timeout=self.timeout
            )
            self.model = config['ollama_model']
        else:  # OPENAI
            self.client = OpenAI(
                api_key=config['openai_api_key'],
                timeout=self.timeout
            )
            self.model = config['openai_model']

    def _make_request_with_retry(self, messages: List[Dict[str, str]], max_tokens: int = 500, response_format: Optional[Dict] = None) -> tuple[Optional[str], Optional[Dict]]:
        """
        Make API request with exponential backoff retry logic
        Returns: (content, diagnostics)
        """
        import time as time_module
        start_time = time_module.time()
        diagnostics = {
            "model": self.model,
            "max_tokens": max_tokens,
            "tokens_used": 0,
            "tokens_limit": max_tokens,
            "duration": 0,
            "finish_reason": None
        }

        for attempt in range(self.max_retries):
            try:
                # Build request parameters
                params = {
                    "messages": messages,
                    "max_completion_tokens": max_tokens,
                    "model": self.model
                }

                # Add response_format for Ollama structured output
                if response_format:
                    params["response_format"] = response_format

                # Increase context window for Ollama (default 4096 is too small for PDFs)
                if self.provider == Provider.OLLAMA:
                    params["extra_body"] = {"options": {"num_ctx": 32768}}

                response = self.client.chat.completions.create(**params)

                if hasattr(response, 'choices') and len(response.choices) > 0:
                    choice = response.choices[0]
                    content = choice.message.content
                    finish_reason = choice.finish_reason

                    # Check for token limit exceeded
                    if finish_reason == 'length':
                        error_msg = (
                            f"✗ CRITICAL: Response truncated due to token limit!\n"
                            f"  Model: {self.model}\n"
                            f"  Max tokens: {max_tokens}\n"
                            f"  Finish reason: {finish_reason}\n"
                            f"  Content length: {len(content) if content else 0} chars\n"
                            f"  Suggestion: Increase max_tokens in ai_service.py (current: {max_tokens})"
                        )
                        print(error_msg)
                        raise ValueError(f"Response truncated due to token limit (max_tokens={max_tokens}). Increase max_tokens and retry.")

                    # Handle empty responses from GPT-5-mini
                    if content is None or content.strip() == "":
                        print(f"⚠ Empty response, retrying... (attempt {attempt + 1}/{self.max_retries})")
                        print(f"  Response object: choices={len(response.choices)}, finish_reason={finish_reason}")
                        print(f"  Model: {self.model}, max_tokens: {max_tokens}")
                        if attempt < self.max_retries - 1:
                            time.sleep(self.retry_delay)
                            continue
                        else:
                            print(f"✗ All retries exhausted. Last finish_reason: {finish_reason}")
                            raise ValueError(f"Empty response after {self.max_retries} retries (finish_reason: {finish_reason})")

                    # Success - log completion stats and capture diagnostics
                    diagnostics["finish_reason"] = finish_reason
                    diagnostics["duration"] = time_module.time() - start_time

                    if hasattr(response, 'usage'):
                        diagnostics["tokens_used"] = response.usage.completion_tokens
                        print(f"✓ AI request completed: {response.usage.completion_tokens}/{max_tokens} tokens used")

                    return content, diagnostics
                else:
                    return None, diagnostics

            except Exception as e:
                error_msg = str(e)
                is_last_attempt = attempt == self.max_retries - 1

                # Log all errors
                print(f"✗ AI API Error (attempt {attempt + 1}/{self.max_retries}): {type(e).__name__}: {error_msg}")

                # Handle specific error types
                if "rate_limit" in error_msg.lower():
                    wait_time = self.retry_delay * (2 ** attempt)  # Exponential backoff
                    if not is_last_attempt:
                        print(f"⚠ Rate limit hit, retrying in {wait_time}s... (attempt {attempt + 1}/{self.max_retries})")
                        time.sleep(wait_time)
                        continue

                elif "timeout" in error_msg.lower():
                    if not is_last_attempt:
                        print(f"⚠ Request timeout, retrying... (attempt {attempt + 1}/{self.max_retries})")
                        time.sleep(self.retry_delay)
                        continue

                elif "connection" in error_msg.lower():
                    if not is_last_attempt:
                        print(f"⚠ Connection error, retrying... (attempt {attempt + 1}/{self.max_retries})")
                        time.sleep(self.retry_delay)
                        continue

                # If it's the last attempt or unrecoverable error, raise
                if is_last_attempt:
                    diagnostics["duration"] = time_module.time() - start_time
                    diagnostics["error"] = error_msg
                    print(f"✗ Request failed after {self.max_retries} attempts: {error_msg}")
                    raise

        diagnostics["duration"] = time_module.time() - start_time
        return None, diagnostics

    def categorize_item(self, title: str, attributes: str = "") -> CategorizationResult:
        """
        Categorize a single item with error handling and schema validation
        """
        # Get existing categories from database if available (Sprint 12)
        existing_subcategories = None
        db_parent_categories = None
        if self.db:
            try:
                from ..services.category_service import CategoryService
                cat_service = CategoryService(self.db)
                existing_subcategories = cat_service.get_existing_subcategories_map()
                db_parent_categories = cat_service.get_parent_categories_map()
            except Exception as e:
                logger.warning(f"Could not load existing categories: {e}")

        category_list = get_category_list_for_prompt(existing_subcategories, db_parent_categories)

        prompt = f"""You are an inventory categorization expert.

Categorize this item by choosing the MOST SPECIFIC category and subcategory from the allowed list below.

Item Title: {title}
Attributes: {attributes}

{category_list}

CRITICAL RULES:
1. You MUST choose a category and subcategory from the list above - DO NOT create new ones
2. Choose the MOST SPECIFIC subcategory that applies
3. If unsure, use "Other" with appropriate subcategory
4. Extract 5-8 searchable tags (lowercase, use hyphens for multi-word):
   Priority order:
   - Brand name if identifiable
   - Model/part number if specified
   - Material type (plastic, metal, steel, aluminum, etc.)
   - Key specifications with units (voltage, current, weight, size, pitch, etc.)
   - Color/variant if relevant
   - Package type for electronics (smd, through-hole, surface-mount, etc.)
   - Component/item type (what the item is)
   - Interface/protocol for electronics (communication standards, connectors)
   - Key features (waterproof, adjustable, rechargeable, etc.)
5. ALL tags must be lowercase, no spaces, use hyphens for multi-word (e.g., "usb-c", "3.3v", "black")

Respond ONLY with valid JSON in this exact format:
{{
    "category": "exact category name from list above",
    "subcategory": "exact subcategory name from list above",
    "confidence": "high/medium/low",
    "reasoning": "brief explanation of why this category fits",
    "tags": ["brand", "type", "key_spec1", "key_spec2"]
}}"""

        try:
            # Use structured output for Ollama to enforce JSON schema
            response_format = CATEGORIZATION_SCHEMA if self.provider == Provider.OLLAMA else None

            result_text, _ = self._make_request_with_retry(
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert at categorizing electronics and components. Always respond with valid JSON only.",
                    },
                    {
                        "role": "user",
                        "content": prompt,
                    }
                ],
                max_tokens=self.max_tokens_categorization,
                response_format=response_format
            )

            if not result_text or result_text.strip() == "":
                return CategorizationResult(
                    category="Uncategorized",
                    subcategory="Unknown",
                    confidence="low",
                    reasoning="Empty response from AI",
                    tags=[],
                    success=False,
                    error="Empty response"
                )

            # Parse JSON response
            result = json.loads(result_text)

            # Debug: Log what AI returned
            print(f"🤖 AI categorization result for '{title[:50]}':")
            print(f"   Raw category: {result.get('category')}")
            print(f"   Raw subcategory: {result.get('subcategory')}")
            print(f"   Tags: {result.get('tags', [])}")

            # Validate and normalize category/subcategory against schema
            raw_category = result.get("category", "Other")
            raw_subcategory = result.get("subcategory", "Miscellaneous")

            is_valid, validated_category, validated_subcategory = validate_category(
                raw_category, raw_subcategory
            )

            print(f"   Validated: {validated_category} > {validated_subcategory}")

            return CategorizationResult(
                category=validated_category,
                subcategory=validated_subcategory,
                confidence=result.get("confidence", "low"),
                reasoning=result.get("reasoning", ""),
                tags=result.get("tags", []),
                success=True
            )

        except json.JSONDecodeError as e:
            return CategorizationResult(
                category="Uncategorized",
                subcategory="Unknown",
                confidence="low",
                reasoning="Failed to parse AI response",
                tags=[],
                success=False,
                error=f"JSON parse error: {str(e)}"
            )

        except Exception as e:
            return CategorizationResult(
                category="Uncategorized",
                subcategory="Unknown",
                confidence="low",
                reasoning="AI categorization failed",
                tags=[],
                success=False,
                error=str(e)
            )

    def categorize_batch(self, items: List[Dict[str, Any]], progress_callback=None) -> List[CategorizationResult]:
        """
        Categorize multiple items with progress tracking

        Args:
            items: List of items with 'title' and optional 'attributes'
            progress_callback: Optional callback function(current, total, item_title)

        Returns:
            List of CategorizationResult objects
        """
        results = []
        total = len(items)

        for i, item in enumerate(items, 1):
            title = item.get("title", "")
            attributes = item.get("attributes", "")

            if progress_callback:
                progress_callback(i, total, title)

            result = self.categorize_item(title, attributes)
            results.append(result)

            # Small delay to avoid rate limiting
            if i < total:
                time.sleep(0.5)

        return results

    def parse_order_text(self, text: str, source: str = "unknown") -> ParsedOrder:
        """
        Parse pasted order/invoice text and extract items with categorization

        Args:
            text: Raw pasted text from email, PDF, or manual entry
            source: Source identifier (email, pdf, mouser, digikey, amazon, manual)

        Returns:
            ParsedOrder with order metadata and extracted items
        """
        # Get existing categories from database if available (Sprint 12)
        existing_subcategories = None
        db_parent_categories = None
        if self.db:
            try:
                from ..services.category_service import CategoryService
                cat_service = CategoryService(self.db)
                existing_subcategories = cat_service.get_existing_subcategories_map()
                db_parent_categories = cat_service.get_parent_categories_map()
            except Exception as e:
                logger.warning(f"Could not load existing categories: {e}")

        category_list = get_category_list_for_prompt(existing_subcategories, db_parent_categories)

        prompt = f"""You are an expert at extracting inventory items from order confirmations, invoices, and receipts.

Extract ALL items from this order text and structure them according to the schema below.

CRITICAL INSTRUCTIONS:
1. Extract EVERY item mentioned - don't skip any
2. Each item should be ONE entry (don't split by quantity)
3. Categorize using ONLY the allowed categories below
4. Extract rich metadata: SKU, specs, units per package, brand, model
5. For AliExpress: detect "Color/Size:" variants and units like "10 pcs/lot"

IMPORTANT - JSON INPUT DETECTION:
If the input is structured JSON (contains fields like "orderId", "storeName", "productUrl"):
- Extract order_id from: "orderId" field
- Extract supplier from: "storeName" field
- Extract product_url from: "productUrl" field
- Extract image_url from: "imageUrl" field
- Extract product_id from: "productId" or "skuId" field
- Extract sku from: "skuId" field

QUANTITY EXTRACTION RULES (PRIORITY ORDER):
1. EXPLICIT MARKERS (highest priority):
   - "× N", "x N" (e.g., "PLA Basic × 2" = quantity 2)
   - "Qty: N", "Count: N", "Quantity: N" when clearly showing item count

2. ATTRIBUTES FIELD (when Quantity=1 but attributes suggest more):
   - Patterns: "N PCS", "N pcs", "N Pieces", "N pieces", "Nsets", "Package Quantity: N"
   - Examples:
     * "Attributes: 8 PCS 3V 1500" = quantity 8
     * "Attributes: 420pcs 1set" = quantity 420
     * "Attributes: 50 Pieces" = quantity 50
     * "Size: 5pcs" = quantity 5
   - If found, OVERRIDE the "Quantity: 1" field

3. STATED QUANTITY (fallback):
   - Use "Quantity: N" only if no explicit markers AND no quantity in attributes

MULTIPLE ORDERS:
- Detect different Order IDs - each unique Order ID is a SEPARATE order
- Group items by their Order ID
- Return items array with all items from ALL orders (backend will group them)

Order Text:
{text}

{category_list}

Respond ONLY with valid JSON matching this exact schema:
{{
  "import_metadata": {{
    "source": "{source}",
    "confidence": "high|medium|low",
    "notes": "any parsing issues or ambiguities"
  }},
  "order": {{
    "order_number": "extracted order number or null",
    "order_date": "ISO date (YYYY-MM-DD) or null",
    "supplier": "supplier name (AliExpress, Mouser, DigiKey, etc) or null",
    "total_cost": 0.00,
    "currency": "AUD|USD|EUR|GBP|CNY or null",
    "status": "delivered|shipped|pending or null"
  }},
  "items": [
    {{
      "title": "Clean item name (remove generic words like 'Free Shipping')",
      "sku": "SKU ID or part/model number (from 'skuId' in JSON or text) or null",
      "quantity": EXTRACT USING PRIORITY RULES ABOVE,
      "price_per_unit": 0.00,
      "attributes": "Size, Color, Variant (from 'attributes' field in JSON or extract from text)",
      "order_id": "REQUIRED: Extract from 'orderId' field (JSON) or 'Order ID:' (text) - null if not found",
      "supplier": "REQUIRED: Extract from 'storeName' field (JSON) or 'Store:' (text) - null if not found",
      "product_url": "REQUIRED: Extract from 'productUrl' field (JSON) or 'Product URL:' (text) - null if not found",
      "image_url": "REQUIRED: Extract from 'imageUrl' field (JSON) or 'Product Image URL:' (text) - null if not found",
      "product_id": "REQUIRED: Extract from 'productId' field (JSON) or 'Product ID:' (text) - null if not found",
      "ai_categorization": {{
        "category": "EXACT category from allowed list above",
        "subcategory": "EXACT subcategory from allowed list above",
        "confidence": "high|medium|low",
        "reasoning": "brief explanation",
        "tags": ["brand", "model", "type", "key_specs"],
        "suggested_location": "Workshop|Office|Storage|null"
      }},
      "specifications": {{
        "units_per_package": 1,
        "brand": "manufacturer or null",
        "model": "model number or null",
        "key_specs": {{"spec_name": "value"}}
      }}
    }}
  ]
}}

IMPORTANT: Choose categories from the allowed list ONLY. Do not invent new categories."""

        try:
            # Use structured output for Ollama to enforce JSON schema
            response_format = ORDER_PARSING_SCHEMA if self.provider == Provider.OLLAMA else None

            result_text, diagnostics = self._make_request_with_retry(
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert at parsing orders and categorizing electronics. Always respond with valid JSON only.",
                    },
                    {
                        "role": "user",
                        "content": prompt,
                    }
                ],
                max_tokens=self.max_tokens_order_parsing,
                response_format=response_format
            )

            if not result_text or result_text.strip() == "":
                return ParsedOrder(
                    import_metadata={"source": source, "confidence": "low", "error": "Empty AI response"},
                    order={},
                    items=[],
                    success=False,
                    error="Empty response from AI"
                )

            # Parse JSON response
            result = json.loads(result_text)

            # Validate required fields
            if "items" not in result or len(result["items"]) == 0:
                return ParsedOrder(
                    import_metadata=result.get("import_metadata", {"source": source}),
                    order=result.get("order", {}),
                    items=[],
                    success=False,
                    error="No items extracted from text"
                )

            return ParsedOrder(
                import_metadata=result.get("import_metadata", {"source": source}),
                order=result.get("order", {}),
                items=result.get("items", []),
                success=True,
                diagnostics=diagnostics
            )

        except ValueError as e:
            # Token limit or validation errors
            error_msg = str(e)
            if "token limit" in error_msg.lower():
                return ParsedOrder(
                    import_metadata={"source": source, "error": "token_limit_exceeded"},
                    order={},
                    items=[],
                    success=False,
                    error=f"Response truncated - increase max_tokens. {error_msg}",
                    error_type="token_limit_exceeded",
                    diagnostics=diagnostics if 'diagnostics' in locals() else None
                )
            else:
                return ParsedOrder(
                    import_metadata={"source": source, "error": "validation_error"},
                    order={},
                    items=[],
                    success=False,
                    error=f"Validation failed: {error_msg}",
                    error_type="validation_error",
                    diagnostics=diagnostics if 'diagnostics' in locals() else None
                )

        except json.JSONDecodeError as e:
            return ParsedOrder(
                import_metadata={"source": source, "error": "invalid_json"},
                order={},
                items=[],
                success=False,
                error=f"AI returned invalid JSON: {str(e)}",
                error_type="invalid_json",
                diagnostics=diagnostics if 'diagnostics' in locals() else None
            )

        except Exception as e:
            # Generic error handler
            error_msg = str(e)
            print(f"✗ Unexpected error in parse_order_text: {type(e).__name__}: {error_msg}")
            return ParsedOrder(
                import_metadata={"source": source, "error": type(e).__name__.lower()},
                order={},
                items=[],
                success=False,
                error=f"Parse failed: {error_msg}",
                error_type="generic_error",
                diagnostics=diagnostics if 'diagnostics' in locals() else None
            )

    def parse_aliexpress_item(self, title: str, attributes: str, packages_ordered: int) -> ParsedAliExpressItem:
        """
        Parse AliExpress item to extract refined title and accurate quantities

        Args:
            title: Generic product title (may list multiple variants)
            attributes: Specific attributes of the variant ordered
            packages_ordered: Number of packages ordered

        Returns:
            ParsedAliExpressItem with refined title and quantities
        """
        prompt = f"""You are an expert at parsing AliExpress product listings.

The TITLE is generic and lists ALL possible variants.
The ATTRIBUTES tell you which SPECIFIC variant was ordered.

Your task: Create a refined, accurate title and extract quantities.

Generic Title: {title}
Specific Attributes: {attributes}
Packages Ordered: {packages_ordered}

Instructions:
1. refined_title: Remove generic variant lists from title, keep only what matches the attributes. Make it concise and specific.
2. units_per_package: Extract how many individual units/pieces come in ONE package (look for "10pcs", "50PCS", "Package Quantity: 100PCS", etc. in BOTH title AND attributes)
3. total_units: packages_ordered × units_per_package
4. key_specs: Extract important specs from attributes (pin count, size, color, voltage, etc.) as key-value pairs
5. description: Brief description of what this item is (1-2 sentences)

Examples:
- Title: "10pcs dip 6P 10P 20P 26P..." + Attributes: "Pins: 10P, Package Quantity: 10PCS" → refined_title: "2.54MM 10-Pin DIP Male Socket", units_per_package: 10
- Title: "5 Pcs QFP 32 40 48..." + Attributes: "" → refined_title: "QFP to DIP Adapter PCB (5 pcs)", units_per_package: 5
- Title: "Crimping Pliers..." + Attributes: "Model: SN-58B" → refined_title: "SN-58B Crimping Pliers", units_per_package: 1

CRITICAL: If it's a tool, single item, or no quantity indicators, units_per_package = 1

Respond with ONLY valid JSON:
{{
  "refined_title": "specific product title",
  "units_per_package": 10,
  "total_units": 10,
  "key_specs": {{"pins": "10P", "pitch": "2.54mm"}},
  "description": "Brief description"
}}"""

        try:
            response, _ = self._make_request_with_retry(
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert at parsing product data. Always respond with valid JSON only."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                max_tokens=self.max_tokens_item_parsing
            )

            if not response:
                return ParsedAliExpressItem(
                    refined_title=title[:100],
                    units_per_package=1,
                    total_units=packages_ordered,
                    key_specs={},
                    description="",
                    success=False,
                    error="Empty response from AI"
                )

            # Parse JSON response
            result = json.loads(response)

            return ParsedAliExpressItem(
                refined_title=result.get("refined_title", title[:100]),
                units_per_package=result.get("units_per_package", 1),
                total_units=result.get("total_units", packages_ordered),
                key_specs=result.get("key_specs", {}),
                description=result.get("description", ""),
                success=True
            )

        except json.JSONDecodeError as e:
            return ParsedAliExpressItem(
                refined_title=title[:100],
                units_per_package=1,
                total_units=packages_ordered,
                key_specs={},
                description="",
                success=False,
                error=f"JSON parse error: {str(e)}"
            )

        except Exception as e:
            return ParsedAliExpressItem(
                refined_title=title[:100],
                units_per_package=1,
                total_units=packages_ordered,
                key_specs={},
                description="",
                success=False,
                error=str(e)
            )

    def test_connection(self) -> bool:
        """Test API connection"""
        try:
            print(f"  Connecting to {self.provider.value}...")
            print(f"  Model: {self.model}")
            response, _ = self._make_request_with_retry(
                messages=[
                    {
                        "role": "system",
                        "content": "You are a helpful assistant.",
                    },
                    {
                        "role": "user",
                        "content": "Say 'OK' if you can read this.",
                    }
                ],
                max_tokens=100
            )

            if response is not None and len(response) > 0:
                print(f"  Response: {response}")
                return True
            else:
                print(f"  Empty response received")
                return False

        except Exception as e:
            print(f"✗ Connection test failed: {type(e).__name__}: {e}")
            return False


def main():
    """Test the AI service"""
    print("Testing AI Service...\n")

    # Initialize service
    service = AIService()

    # Test connection
    print("\n1. Testing connection...")
    if service.test_connection():
        print("✓ Connection successful!\n")
    else:
        print("✗ Connection failed!\n")
        return

    # Test single categorization
    print("2. Testing single item categorization...")
    result = service.categorize_item(
        "TC2030-IDC-NL-10 6-Pin Programming Cable",
        "Color: Blue"
    )

    if result.success:
        print(f"✓ Category: {result.category} > {result.subcategory}")
        print(f"  Confidence: {result.confidence}")
        print(f"  Tags: {', '.join(result.tags)}")
        print(f"  Reasoning: {result.reasoning}\n")
    else:
        print(f"✗ Categorization failed: {result.error}\n")


if __name__ == "__main__":
    main()
