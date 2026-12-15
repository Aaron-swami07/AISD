"""Inspection rollout route admission before endpoint auth/session dependencies."""
from fastapi import Request,HTTPException
from app.core.config import settings
from app.db.session import engine
from app.services.deployment_scope import inspect_http_scope,normalized_route_template,DeploymentUnavailable


def require_inspection_scope(request:Request):
    route=request.scope.get('route')
    try:
        template=normalized_route_template(getattr(route,'path',''),request.scope.get('path',''),settings.API_V1_PREFIX)
        inspect_http_scope(engine,method=request.method,route_template=template,api_prefix=settings.API_V1_PREFIX)
    except DeploymentUnavailable as exc:
        raise HTTPException(503,str(exc)) from exc
