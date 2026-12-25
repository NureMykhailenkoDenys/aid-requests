"""HTTP-маршрути (docs/api-contract.md)."""
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Request

from app.schemas import (
    CommentCreate,
    RequestCreate,
    RequestPatch,
    Status,
    StatusChange,
    Urgency,
)
from app.services import RequestService

router = APIRouter()


def get_service(request: Request) -> RequestService:
    return request.app.state.service


Service = Annotated[RequestService, Depends(get_service)]
RequestId = Annotated[int, Path(ge=1, le=2**63 - 1)]  # V-04: межа INTEGER у SQLite


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/volunteers")
def list_volunteers(service: Service):
    return service.list_volunteers()


@router.post("/requests", status_code=201)
def create_request(body: RequestCreate, service: Service):
    return service.create_request(body)


@router.get("/requests")
def list_requests(service: Service, status: Status | None = None, urgency: Urgency | None = None,
                  view: Literal["all", "urgent"] = "all"):
    return service.list_requests(status, urgency, urgent_only=view == "urgent")


@router.get("/requests/{request_id}")
def get_request(request_id: RequestId, service: Service):
    return service.get_request(request_id)


@router.patch("/requests/{request_id}")
def update_request(request_id: RequestId, body: RequestPatch, service: Service):
    return service.update_request(request_id, body)


@router.patch("/requests/{request_id}/status")
def change_status(request_id: RequestId, body: StatusChange, service: Service):
    return service.change_status(request_id, body)


@router.post("/requests/{request_id}/comments", status_code=201)
def add_comment(request_id: RequestId, body: CommentCreate, service: Service):
    return service.add_comment(request_id, body)


@router.get("/requests/{request_id}/comments")
def list_comments(request_id: RequestId, service: Service):
    return service.list_comments(request_id)


@router.post("/requests/{request_id}/triage")
def advise(request_id: RequestId, service: Service, request: Request):
    # транзакцію читання вже завершено, тому повільний провайдер не блокує базу
    advice, _ = request.app.state.advisor.advise(service.get_open_request(request_id))
    return advice
