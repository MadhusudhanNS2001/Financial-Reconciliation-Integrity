from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class PipelineStep:
    name: str
    type: str
    operation: Optional[str] = None
    prompt: Optional[str] = None
    when: Optional[str] = None
    steps: List[Dict[str, Any]] = field(default_factory=list)
    config: Optional[Dict[str, Any]] = None


@dataclass
class PipelineConfig:
    use_case: str
    dataset: Dict[str, Any]
    pipeline: List[PipelineStep]
    evaluation: Dict[str, Any]
    models: Dict[str, Any]


class WorkflowParser:

    @staticmethod
    def parse(config: Dict[str, Any]) -> PipelineConfig:
        steps = []
        for item in config.get("pipeline", []):
            steps.append(
                PipelineStep(
                    name=item["name"],
                    type=item["type"],
                    operation=item.get("operation"),
                    prompt=item.get("prompt"),
                    when=item.get("when"),
                    steps=item.get("steps", []),
                    config=item.get("config"),
                )
            )

        return PipelineConfig(
            use_case=config["use_case"],
            dataset=config.get("dataset", {}),
            pipeline=steps,
            evaluation=config.get("evaluation", {}),
            models=config.get("models", {}),
        )
