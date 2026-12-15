"""Review-only sports route policy. Never imported by the running API.

Method/template classification is explicit. Authentication, eligibility, policy
switches and service transactions must still authorize each admitted operation.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class RouteRule:
    capability: str
    mutates: bool
    switch: str | None = None


def rules():
    result={}
    def add(capability,method,paths,*,mutates=False,switch=None):
        for path in paths:
            key=(method,path)
            if key in result:raise ValueError('Duplicate route classification')
            result[key]=RouteRule(capability,mutates,switch)
    add('auth.read','POST',['/auth/login'])
    add('auth.write','POST',['/auth/register'],mutates=True,switch='registration_enabled')
    add('auth.write','POST',['/auth/verify-email','/auth/resend-verification'],mutates=True)
    add('safe.read','GET',['/auth/me','/sports','/sports/{sport_id}/formats','/games','/games/{game_id}',
        '/students/me/schedule','/students/me/waitlist','/notifications'])
    add('admin.read','GET',['/admin/capabilities','/admin/users','/admin/analytics','/admin/settings','/admin/audit'])
    add('admin.write','PATCH',['/admin/users/{user_id}/access'],mutates=True)
    add('admin.write','PUT',['/admin/settings'],mutates=True)
    add('sports.write','POST',['/games'],mutates=True,switch='lobby_creation_enabled')
    add('sports.write','GET',['/games/slots','/restrictions/me','/games/{game_id}/waitlist/me',
        '/games/{game_id}/ownership'],mutates=True)
    add('sports.write','POST',['/games/{game_id}/participants','/games/{game_id}/participants/me/undo-leave',
        '/games/{game_id}/cancel','/games/{game_id}/coordinator-cancel',
        '/games/{game_id}/waitlist','/games/{game_id}/waitlist/claim',
        '/games/{game_id}/ownership/relinquish','/games/{game_id}/ownership/claim',
        '/penalty-waivers','/penalty-waivers/{waiver_id}/review'],mutates=True)
    add('sports.write','DELETE',['/games/{game_id}/participants/me','/games/{game_id}/waitlist/me',
        '/games/slots/{slot_id}','/games/slots/date/{campus_date}'],mutates=True)
    add('sports.read','GET',['/games/{game_id}/leave-recovery-attempts','/penalty-waivers','/penalty-waivers/me'])
    add('inbox.write','PATCH',['/notifications/{notification_id}/read'],mutates=True)
    add('attendance.read','GET',['/games/{game_id}/witness-opportunities',
        '/no-show-reports/{report_id}/witness-eligibility','/games/{game_id}/attendance/me',
        '/games/{game_id}/attendance','/no-show-reports/me','/no-show-reports/{report_id}',
        '/coordinator/no-show-reports'])
    add('attendance.write','POST',['/games/{game_id}/attendance/check-in','/games/{game_id}/no-show-reports',
        '/no-show-reports/{report_id}/statements','/no-show-reports/{report_id}/response',
        '/coordinator/no-show-reports/{report_id}/decision'],mutates=True)
    return result


def admit(method,template,capabilities,*,registration=False,creation=False):
    """Pure proposed decision, not deployment authority. No DB/engine access."""
    rule=rules().get((method,template))
    if rule is None or 'policy' not in capabilities or rule.capability not in capabilities:return False
    if rule.switch=='registration_enabled' and registration is not True:return False
    if rule.switch=='lobby_creation_enabled' and creation is not True:return False
    return True
