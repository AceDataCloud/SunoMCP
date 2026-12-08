"""Form fields and execution for the suno Langflow integration."""

from __future__ import annotations

import asyncio
from typing import Any, ClassVar

from lfx.custom.custom_component.component import Component
from lfx.io import (
    BoolInput,
    DictInput,
    DropdownInput,
    HandleInput,
    IntInput,
    MessageTextInput,
    MultilineInput,
    Output,
    SecretStrInput,
)
from lfx.schema.data import Data

from lfx_acedatacloud_suno.client import normalize, post_json
from lfx_acedatacloud_suno.specs import SERVICES, Field, Service

MAX_WAIT_SECONDS = 240


def _key(value: Any) -> str:
    if hasattr(value, "get_secret_value"):
        value = value.get_secret_value()
    return str(value or "").strip()


def _field_input(field: Field) -> Any:
    kwargs = {
        "name": field.name,
        "display_name": field.label,
        "required": field.required,
        "value": field.default,
    }
    if field.info:
        kwargs["info"] = field.info
    if field.options:
        return DropdownInput(**kwargs, options=list(field.options), combobox=field.name == "model")
    if field.kind == "multiline":
        return MultilineInput(**kwargs, tool_mode=True)
    if field.kind == "int":
        return IntInput(**kwargs)
    if field.kind == "bool":
        return BoolInput(**kwargs)
    if field.kind == "list":
        kwargs["value"] = list(field.default)
        return MessageTextInput(**kwargs, is_list=True, tool_mode=True)
    return MessageTextInput(**kwargs, tool_mode=True)


def generation_inputs(service_name: str) -> list[Any]:
    service = SERVICES[service_name]
    return [
        SecretStrInput(name="api_key", display_name="Ace Data Cloud API key", required=True),
        *(_field_input(field) for field in service.fields),
        DictInput(
            name="extra_parameters",
            display_name="Additional route parameters",
            value={"async": True} if service.task_path else {},
            advanced=True,
            info="Only published fields for this action are accepted. Leave empty for the first run.",
        ),
    ]


def task_inputs(service_name: str) -> list[Any]:
    service = SERVICES[service_name]
    inputs = [
        SecretStrInput(name="api_key", display_name="Ace Data Cloud API key", required=True),
        HandleInput(
            name="submitted_task",
            display_name="Submitted task",
            input_types=["Data", "JSON"],
            required=False,
            info=f"Connect the {service.display} generation result to query the same task.",
        ),
        MessageTextInput(
            name="task_id",
            display_name="Task ID",
            required=False,
            info="Or paste an existing task ID. No generation is performed by this component.",
        ),
    ]
    inputs.append(
        IntInput(
            name="wait_seconds",
            display_name="Wait up to seconds",
            value=0,
            advanced=True,
            info="0 makes one read-only query; at most 240 seconds queries only this task.",
        )
    )
    return inputs


def _payload(service: Service, component: Component) -> tuple[str, dict[str, Any], dict[str, str]]:
    body = dict(service.fixed)
    for field in service.fields:
        value = getattr(component, field.name, field.default)
        if isinstance(value, str):
            value = value.strip()
        if field.required and (value is None or value == ""):
            raise ValueError(f"{field.label} is required.")
        if value is not None and value != "" and value != [] and value != ():
            body[field.name] = value
    extra = getattr(component, "extra_parameters", None) or {}
    if not isinstance(extra, dict):
        raise TypeError("Additional route parameters must be an object.")
    unknown = set(extra) - set(service.advanced)
    if unknown:
        raise ValueError(f"Unsupported additional parameter: {min(unknown)}.")
    if set(extra) & set(body):
        raise ValueError("Additional parameters may not override a visible or fixed field.")
    body.update({k: v for k, v in extra.items() if v is not None})
    return service.path, body, {}


class AceGenerationComponent(Component):
    """Base for one explicit service action. Subclasses set service_name."""

    service_name: str = ""
    outputs: ClassVar[list[Output]] = [
        Output(display_name="Result and task ID", name="result", method="run")
    ]

    async def run(self) -> Data:
        service = SERVICES[self.service_name]
        path, body, headers = _payload(service, self)
        payload = await post_json(path, _key(self.api_key), body, headers=headers)
        return Data(data=normalize(payload, service=self.service_name))


class AceTaskComponent(Component):
    """Read only the submitted task ID; a workflow retry never generates media."""

    service_name: str = ""
    outputs: ClassVar[list[Output]] = [
        Output(display_name="Task result", name="result", method="run")
    ]

    async def run(self) -> Data:
        service = SERVICES[self.service_name]
        if not service.task_path:
            raise ValueError(f"{service.display} has no async task endpoint.")
        submitted = getattr(self, "submitted_task", None)
        linked = (
            submitted.data
            if isinstance(submitted, Data)
            else submitted
            if isinstance(submitted, dict)
            else None
        )
        if linked is not None and linked.get("service") != self.service_name:
            raise ValueError("The connected task belongs to a different Ace Data Cloud service.")
        task_id = str((linked or {}).get("task_id") or getattr(self, "task_id", "") or "").strip()
        if linked is not None and not task_id and linked.get("status") in {"succeeded", "failed"}:
            return Data(data=linked)
        if not task_id:
            raise ValueError("Connect a submitted task or enter its task ID.")
        wait_seconds = int(getattr(self, "wait_seconds", 0) or 0)
        if not 0 <= wait_seconds <= MAX_WAIT_SECONDS:
            raise ValueError("Wait seconds must be from 0 to 240.")
        deadline = asyncio.get_running_loop().time() + wait_seconds
        lookup = {"action": "retrieve", "id": task_id}
        last_result = {
            "service": self.service_name,
            "status": "pending",
            "success": False,
            "task_id": task_id,
            "trace_id": "",
            "media_urls": [],
            "result": {},
        }
        while True:
            if wait_seconds:
                remaining = deadline - asyncio.get_running_loop().time()
                if remaining <= 0:
                    return Data(data=last_result)
                try:
                    payload = await asyncio.wait_for(
                        post_json(service.task_path, _key(self.api_key), lookup),
                        timeout=remaining,
                    )
                except TimeoutError:
                    return Data(data=last_result)
            else:
                payload = await post_json(service.task_path, _key(self.api_key), lookup)
            if isinstance(payload, dict):
                returned_id = payload.get("id") or payload.get("task_id")
                if returned_id and returned_id != task_id:
                    raise ValueError("Suno returned a different task ID.")
            result = normalize(
                payload, service=self.service_name, retrieved=True, requested_task_id=task_id
            )
            last_result = result
            if result["status"] != "pending" or asyncio.get_running_loop().time() >= deadline:
                return Data(data=result)
            await asyncio.sleep(min(5, max(0, deadline - asyncio.get_running_loop().time())))
