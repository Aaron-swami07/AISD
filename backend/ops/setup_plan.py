"""Validate an initial setup proposal without importing database configuration.

Preview only: no database access, passwords, account creation or activation path.
Keep filled-in proposals in the private .local-ops directory, not in Git.
"""
import argparse
import hashlib
import json
from pathlib import Path
import unicodedata
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StrictBool, ValidationError, field_validator, model_validator


def canonical_name(value):
    return ''.join(c for c in unicodedata.normalize('NFKD',value.strip()).casefold() if not unicodedata.combining(c))


class Proposal(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)


class StaffProposal(Proposal):
    full_name: str=Field(min_length=1,max_length=150)
    email: EmailStr
    role: Literal['ADMINISTRATOR','SPORTS_COORDINATOR']

    @field_validator('email',mode='after')
    @classmethod
    def normalize_email(cls,value):return str(value).lower()


class FormatProposal(Proposal):
    name: str=Field(min_length=1,max_length=100)
    min_players: int=Field(strict=True,ge=1,le=2147483647)
    max_players: int=Field(strict=True,ge=1,le=2147483647)

    @model_validator(mode='after')
    def capacity(self):
        if self.max_players<self.min_players:raise ValueError('Maximum must be at least minimum.')
        return self


class SportProposal(Proposal):
    name: str=Field(min_length=1,max_length=100)
    category: Literal['INDOOR','OUTDOOR']
    formats: list[FormatProposal]=Field(min_length=1)

    @model_validator(mode='after')
    def distinct_formats(self):
        names=[canonical_name(f.name) for f in self.formats]
        if len(names)!=len(set(names)):raise ValueError('Duplicate format names.')
        return self


class CampusProposal(Proposal):
    campus_name: str=Field(min_length=1,max_length=80)
    announcement: str=Field(max_length=240)
    registration_enabled: StrictBool
    lobby_creation_enabled: StrictBool


class SetupProposal(Proposal):
    version: Literal[1]
    reason: str=Field(min_length=1,max_length=1000)
    staff: list[StaffProposal]=Field(min_length=2)
    campus: CampusProposal
    sports: list[SportProposal]=Field(min_length=1)

    @model_validator(mode='after')
    def identities(self):
        roles={s.role for s in self.staff}
        if roles!={'ADMINISTRATOR','SPORTS_COORDINATOR'}:raise ValueError('Both staff roles are required.')
        emails=[s.email for s in self.staff]
        if len(emails)!=len(set(emails)):raise ValueError('Staff emails must be distinct.')
        names=[canonical_name(s.name) for s in self.sports]
        if len(names)!=len(set(names)):raise ValueError('Duplicate sport names.')
        return self

    def review_summary(self):
        canonical=json.dumps(self.model_dump(mode='json'),sort_keys=True,separators=(',',':'))
        return dict(valid=True,proposal_sha256=hashlib.sha256(canonical.encode()).hexdigest(),
            administrator_accounts=sum(s.role=='ADMINISTRATOR' for s in self.staff),
            coordinator_accounts=sum(s.role=='SPORTS_COORDINATOR' for s in self.staff),
            sports=len(self.sports),formats=sum(len(s.formats) for s in self.sports),
            registration_enabled=self.campus.registration_enabled,
            lobby_creation_enabled=self.campus.lobby_creation_enabled,
            database_connections=0,database_writes=0,activation=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan',type=Path,required=True,help='Private JSON proposal; preview only')
    args=parser.parse_args()
    try:
        proposal=SetupProposal.model_validate_json(args.plan.read_text(encoding='utf-8'))
    except ValidationError as exc:
        # Never echo field values, Pydantic inputs, emails, passwords or raw JSON.
        print(json.dumps({'valid':False,'errors':[{'field':list(e['loc']),'type':e['type']} for e in exc.errors(include_input=False)],'database_connections':0}))
        return 2
    except (OSError,UnicodeError):
        print(json.dumps({'valid':False,'error':'Proposal file unavailable.','database_connections':0}))
        return 2
    print(json.dumps(proposal.review_summary(),indent=2))
    return 0


if __name__=='__main__':raise SystemExit(main())
