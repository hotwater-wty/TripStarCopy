"""轻量业务 Skill 注册表与按需加载器（Progressive Disclosure）

设计说明：
1. 每个业务 Skill 是一个独立的 Markdown 文件，包含 YAML Frontmatter 元数据：
   - name: Skill 唯一标识
   - description: 一句话触发说明
   - when: 加载条件（always | multi_city | non_zh）
   - priority: 注入优先级（数字越小越靠前）
2. 支持两种常见的 Agent Workflow 接入模式：
   - 确定性条件注入：由 LangGraph 的 load_skills_node 按请求上下文筛选并注入规划 Prompt（主流程使用，零额外 Token 往返）。
   - Agent 自主拉取工具：create_load_skill_tool() 将同一套 Skill 目录暴露为 LangChain Tool，便于演示 Progressive Disclosure。
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

import yaml
from langchain_core.tools import BaseTool, tool

from ..models.schemas import TripRequest

_SKILLS_DIR = Path(__file__).resolve().parent


@dataclass(frozen=True)
class SkillDocument:
    """解析后的业务 Skill 对象。"""

    name: str
    description: str
    when: str
    priority: int
    body: str
    path: Path


def _parse_skill_file(path: Path) -> Optional[SkillDocument]:
    """解析带 YAML Frontmatter 的 Markdown Skill 文件。"""
    raw = path.read_text(encoding="utf-8").strip()
    if not raw.startswith("---"):
        return None

    parts = raw.split("---", 2)
    if len(parts) < 3:
        return None

    meta = yaml.safe_load(parts[1]) or {}
    if not isinstance(meta, dict) or not meta.get("name"):
        return None

    return SkillDocument(
        name=str(meta["name"]).strip(),
        description=str(meta.get("description", "")).strip(),
        when=str(meta.get("when", "always")).strip().lower(),
        priority=int(meta.get("priority", 100)),
        body=parts[2].strip(),
        path=path,
    )


class SkillRegistry:
    """业务 Skill 目录注册表。"""

    def __init__(self, skills_dir: Path = _SKILLS_DIR) -> None:
        self._skills_dir = skills_dir
        self._skills: Dict[str, SkillDocument] = {}
        self.reload()

    def reload(self) -> None:
        """扫描目录重新加载所有 Markdown Skill。"""
        loaded: Dict[str, SkillDocument] = {}
        for md_file in sorted(self._skills_dir.glob("*.md")):
            doc = _parse_skill_file(md_file)
            if doc is not None:
                loaded[doc.name] = doc
        self._skills = loaded

    def list_skills(self) -> List[SkillDocument]:
        """按优先级返回全部已注册 Skill。"""
        return sorted(self._skills.values(), key=lambda s: (s.priority, s.name))

    def get_skill(self, name: str) -> Optional[SkillDocument]:
        return self._skills.get(name)

    def select_for_request(self, request: TripRequest) -> List[SkillDocument]:
        """根据本次旅行请求特征，按条件筛选需要激活的业务 Skill。"""
        is_multi_city = len(request.cities) > 1
        lang = (getattr(request, "language", "zh") or "zh").strip().lower().split("-")[0]
        is_non_zh = lang != "zh"

        matched: List[SkillDocument] = []
        for skill in self.list_skills():
            if skill.when == "always":
                matched.append(skill)
            elif skill.when == "multi_city" and is_multi_city:
                matched.append(skill)
            elif skill.when == "non_zh" and is_non_zh:
                matched.append(skill)
        return matched

    def render_prompt_section(self, skills: List[SkillDocument]) -> str:
        """将选中的业务 Skill 正文拼装为结构化 Prompt 片段。"""
        if not skills:
            return ""
        blocks = [f"### [Skill: {s.name}]\n{s.body}" for s in skills]
        return "## 已激活业务规范（Business Skills）\n\n" + "\n\n".join(blocks)

    def build_catalog_summary(self) -> str:
        """生成仅含 name + description 的目录摘要（供 Agent 按需调用 load_skill 时使用）。"""
        lines = ["可用业务 Skill 目录（如需细节请调用 load_skill 工具）："]
        for s in self.list_skills():
            lines.append(f"- `{s.name}`: {s.description}")
        return "\n".join(lines)

    def create_load_skill_tool(self) -> BaseTool:
        """将 Skill 注册表封装为 LangChain @tool，支持 Agent 自主渐进式拉取。"""
        registry = self

        @tool("load_skill")
        def load_skill(skill_name: str) -> str:
            """按名称加载指定业务 Skill 的完整规范正文。"""
            doc = registry.get_skill(skill_name.strip())
            if doc is None:
                available = ", ".join(s.name for s in registry.list_skills())
                return f"未找到名为 '{skill_name}' 的 Skill。可用列表: {available}"
            return f"# Skill: {doc.name}\n\n{doc.body}"

        return load_skill


_default_registry: Optional[SkillRegistry] = None


def get_skill_registry() -> SkillRegistry:
    """获取默认业务 Skill 注册表单例。"""
    global _default_registry
    if _default_registry is None:
        _default_registry = SkillRegistry()
    return _default_registry
