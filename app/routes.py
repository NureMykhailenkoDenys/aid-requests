"""HTTP-маршрути (docs/api-contract.md)."""
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Request

from app.schemas import RequestCreate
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
def list_requests(service: Service):
    return service.list_requests()


@router.get("/requests/{request_id}")
def get_request(request_id: RequestId, service: Service):
    return service.get_request(request_id)
