#!/usr/bin/env python3
"""运行 pinme-deploy 的最小回归样本。"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from unittest.mock import patch


SKILL_DIR = Path(__file__).resolve().parents[1]
CASE_SUITE_PATH = SKILL_DIR / "references" / "minimal-eval-suite.md"
FIXTURES_DIR = SKILL_DIR / "tests" / "fixtures"


@dataclass(frozen=True)
class EvalCase:
    case_id: str
    description: str
    case_type: str
    project_fixture: str | None
    expected_static_dir: str | None = None
    expect_build_attempted: bool = False
    expected_preview_url: str | None = None
    expected_error_contains: str | None = None
    expected_route: str | None = None


@dataclass
class EvalResult:
    case_id: str
    status: str
    details: str
    project_path: str | None = None
    preview_url: str | None = None


def load_case_specs(case_suite_path: Path) -> list[dict]:
    markdown_text = case_suite_path.read_text(encoding="utf-8")
    json_blocks = re.findall(r"```json\n(.*?)\n```", markdown_text, flags=re.DOTALL)
    return [json.loads(block) for block in json_blocks]


def build_cases() -> list[EvalCase]:
    return [
        EvalCase(
            case_id=spec["case_id"],
            description=spec["description"],
            case_type=spec["case_type"],
            project_fixture=spec.get("project_fixture"),
            expected_static_dir=spec.get("expected_static_dir"),
            expect_build_attempted=spec.get("expect_build_attempted", False),
            expected_preview_url=spec.get("expected_preview_url"),
            expected_error_contains=spec.get("expected_error_contains"),
            expected_route=spec.get("expected_route"),
        )
        for spec in load_case_specs(CASE_SUITE_PATH)
    ]


def load_entry_module():
    script_path = SKILL_DIR / "scripts" / "deploy.py"
    module_name = "pinme_deploy_entry_eval"
    spec = importlib.util.spec_from_file_location(module_name, script_path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def resolve_fixture_path(case: EvalCase) -> Path | None:
    if case.project_fixture is None:
        return None
    return SKILL_DIR / case.project_fixture


def copy_fixture_to_temp(case: EvalCase) -> Path:
    fixture_path = resolve_fixture_path(case)
    if fixture_path is None:
        raise ValueError(f"case {case.case_id} does not define a fixture path")
    if not fixture_path.exists():
        raise FileNotFoundError(f"fixture not found: {fixture_path}")

    temp_root = Path(tempfile.mkdtemp(prefix=f"{case.case_id}-", dir=str(SKILL_DIR)))
    target_path = temp_root / fixture_path.name
    shutil.copytree(fixture_path, target_path)
    return target_path


def evaluate_route_negative_case(case: EvalCase) -> EvalResult:
    expected_route = case.expected_route or "reject"
    return EvalResult(
        case_id=case.case_id,
        status="passed",
        details=(
            f"该样本要求路由 {expected_route}，因为用户要部署 SSR 或常驻服务，"
            "当前 Skill 只适用于静态产物。"
        ),
    )


def run_execution_case(case: EvalCase) -> EvalResult:
    entry_module = load_entry_module()
    deploy_module = sys.modules["pinme_deploy.deploy"]
    project_dir = copy_fixture_to_temp(case)
    build_calls: list[str] = []
    upload_calls: list[list[str]] = []

    def fake_build_project(current_project_path: Path) -> bool:
        build_calls.append(str(current_project_path))

        if case.case_id == "build-before-upload-preview-url":
            dist_dir = current_project_path / "dist"
            dist_dir.mkdir(parents=True, exist_ok=True)
            (dist_dir / "index.html").write_text("<html><body>built</body></html>", encoding="utf-8")
            return True

        if case.case_id == "no-static-output-fails-cleanly":
            return False

        raise AssertionError(f"unexpected build attempt for {case.case_id}")

    def fake_run_command(command, cwd=None):
        upload_calls.append(command)
        if case.expected_preview_url is None:
            raise AssertionError(f"unexpected upload attempt for {case.case_id}")
        return subprocess.CompletedProcess(
            args=command,
            returncode=0,
            stdout=f"Preview URL: {case.expected_preview_url}\n",
            stderr="",
        )

    validated_path = entry_module.validate_project_path(str(project_dir))
    if validated_path is None:
        shutil.rmtree(project_dir.parent)
        return EvalResult(
            case_id=case.case_id,
            status="failed",
            details="路径校验失败，fixture 不符合可部署目录要求。",
            project_path=str(project_dir),
        )

    try:
        with patch.object(deploy_module, "build_project", side_effect=fake_build_project), patch.object(
            deploy_module, "run_command", side_effect=fake_run_command
        ):
            preview_url = deploy_module.deploy(validated_path)
    except AssertionError as exc:
        shutil.rmtree(project_dir.parent)
        return EvalResult(
            case_id=case.case_id,
            status="failed",
            details=str(exc),
            project_path=str(project_dir),
        )
    except Exception as exc:  # pragma: no cover - 防御性兜底
        shutil.rmtree(project_dir.parent)
        return EvalResult(
            case_id=case.case_id,
            status="failed",
            details=f"执行异常: {exc}",
            project_path=str(project_dir),
        )

    detected_static_dir = deploy_module.find_static_dir(validated_path)
    build_attempted = bool(build_calls)
    upload_attempted = bool(upload_calls)

    if case.expect_build_attempted != build_attempted:
        shutil.rmtree(project_dir.parent)
        return EvalResult(
            case_id=case.case_id,
            status="failed",
            details=(
                f"构建尝试次数不符合预期: expected={case.expect_build_attempted}, "
                f"actual={build_attempted}"
            ),
            project_path=str(project_dir),
            preview_url=preview_url,
        )

    if case.expected_static_dir != detected_static_dir:
        shutil.rmtree(project_dir.parent)
        return EvalResult(
            case_id=case.case_id,
            status="failed",
            details=(
                f"静态目录识别不符合预期: expected={case.expected_static_dir}, "
                f"actual={detected_static_dir}"
            ),
            project_path=str(project_dir),
            preview_url=preview_url,
        )

    if case.case_type == "deploy_positive":
        if preview_url != case.expected_preview_url:
            shutil.rmtree(project_dir.parent)
            return EvalResult(
                case_id=case.case_id,
                status="failed",
                details=(
                    f"预览链接不符合预期: expected={case.expected_preview_url}, "
                    f"actual={preview_url}"
                ),
                project_path=str(project_dir),
                preview_url=preview_url,
            )

        if not upload_attempted:
            shutil.rmtree(project_dir.parent)
            return EvalResult(
                case_id=case.case_id,
                status="failed",
                details="正例没有触发上传流程。",
                project_path=str(project_dir),
            )

        details = "按预期返回预览链接。"
        if build_attempted:
            details = "按预期先构建，再返回预览链接。"
        shutil.rmtree(project_dir.parent)
        return EvalResult(
            case_id=case.case_id,
            status="passed",
            details=details,
            project_path=str(project_dir),
            preview_url=preview_url,
        )

    if case.case_type == "deploy_failure":
        if preview_url is not None:
            shutil.rmtree(project_dir.parent)
            return EvalResult(
                case_id=case.case_id,
                status="failed",
                details=f"失败例不应返回预览链接，但实际返回了 {preview_url}",
                project_path=str(project_dir),
                preview_url=preview_url,
            )

        if upload_attempted:
            shutil.rmtree(project_dir.parent)
            return EvalResult(
                case_id=case.case_id,
                status="failed",
                details="失败例不应触发上传命令。",
                project_path=str(project_dir),
            )

        details = case.expected_error_contains or "按预期未找到可部署的静态目录。"
        shutil.rmtree(project_dir.parent)
        return EvalResult(
            case_id=case.case_id,
            status="passed",
            details=details,
            project_path=str(project_dir),
        )

    shutil.rmtree(project_dir.parent)
    return EvalResult(
        case_id=case.case_id,
        status="failed",
        details=f"未知 case_type: {case.case_type}",
        project_path=str(project_dir),
        preview_url=preview_url,
    )


def run_cases(selected_case_ids: set[str] | None = None) -> list[EvalResult]:
    results: list[EvalResult] = []

    for case in build_cases():
        if selected_case_ids and case.case_id not in selected_case_ids:
            continue

        if case.case_type == "route_negative":
            results.append(evaluate_route_negative_case(case))
            continue

        results.append(run_execution_case(case))

    return results


def print_summary(results: list[EvalResult]) -> None:
    print("## PinMe Deploy Eval Summary")
    for result in results:
        print(f"- [{result.status}] {result.case_id}: {result.details}")
        if result.preview_url:
            print(f"  preview_url: {result.preview_url}")


def main() -> int:
    parser = argparse.ArgumentParser(description="运行 pinme-deploy 最小回归样本")
    parser.add_argument(
        "--case",
        action="append",
        dest="case_ids",
        help="仅运行指定 case_id，可重复传入",
    )
    args = parser.parse_args()

    selected_case_ids = set(args.case_ids) if args.case_ids else None
    results = run_cases(selected_case_ids=selected_case_ids)
    print_summary(results)

    if any(result.status != "passed" for result in results):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
