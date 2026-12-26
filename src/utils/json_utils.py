import json

import logging

import re

from typing import Any, Dict, List, Optional, Set

logger = logging.getLogger(__name__)

def parse_json_response(response: Any) -> Dict[str, Any]:
    try:
        if not response:
            return {}
        cleaned = re.sub(
            r"^```(?:json)?\s*|\s*```$",
            "",
            str(response).strip(),
            flags=re.IGNORECASE,
        )
        return json.loads(cleaned)
    except json.JSONDecodeError as e:
        logger.error(f"JSON parse error: {e}")
        return {"raw": response, "error": str(e)}
    except Exception as e:
        logger.error(f"Processing error: {e}")
        return {"raw": response, "error": str(e)}
