"""Inspection rollout route admission before endpoint auth/session dependencies."""
from fastapi import Request,HTTPException
from app.core.config import settings
from app.db.session import engine,read_engine
from app.services.sports_route_policy import rules
from app.services.deployment_scope import inspect_http_scope,normalized_route_template,DeploymentUnavailable


def require_inspection_scope(request:Request):
    route=request.scope.get('route')
    try:
        template=normalized_route_template(getattr(route,'path',''),request.scope.get('path',''),settings.API_V1_PREFIX)
        rule=rules().get((request.method,template[len(settings.API_V1_PREFIX):]))
        selected=engine if rule is not None and rule.mutates else read_engine
        inspect_http_scope(selected,method=request.method,route_template=template,api_prefix=settings.API_V1_PREFIX)
    except DeploymentUnavailable as exc:
        raise HTTPException(503,str(exc)) from exc
