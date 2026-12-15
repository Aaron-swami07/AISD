# Starter sports catalog — owner approved

Approved on 15 December 2026: the five sports, eight formats, categories and player
limits below. The [approval receipt](../ops/starter-catalog.approval.json) binds
that approval to a canonical catalog digest. Approval covers configuration values
only; database writes, account creation and activation remain unapproved. No
catalog rows have been inserted. Both initial policy switches remain paused in
the private proposal, and all runtime gates remain intact.

Five sports and eight formats. These are approved setup values, not inserted database
records or confirmed university programs/facilities. Indoor/outdoor classifications
are proposed app labels and can be changed to match campus practice. No venue
records or venue controls are added.

| Sport | Category | Format | Minimum total | Maximum total |
| --- | --- | --- | ---: | ---: |
| Badminton | Indoor | Singles | 2 | 2 |
| Badminton | Indoor | Doubles | 4 | 4 |
| Table Tennis | Indoor | Singles | 2 | 2 |
| Table Tennis | Indoor | Doubles | 4 | 4 |
| Basketball | Indoor | 3v3 | 6 | 6 |
| Basketball | Indoor | 5v5 | 10 | 10 |
| Football | Outdoor | 5-a-side (campus) | 10 | 10 |
| Volleyball | Indoor | 6v6 | 12 | 12 |

Counts include both sides and the participating creator. They exclude substitutes
and waitlisted students. Football includes two goalkeepers in the total ten.
Its 5-a-side entry is a proposed informal campus format, not regulation 11-a-side
football or a claim that the campus offers an official futsal program.

The proposal uses exact full-side counts: minimum equals maximum. These are app
readiness/capacity choices, not claims about official abandonment rules or legal
minimum players after injuries. No substitute roster slots are modeled here.
The existing app uses the format minimum at its four-hour pre-start readiness
checkpoint. With these values, the full playing group must be confirmed then.
If the owner wants flexible casual games, review different minimums and clearly
label modified formats before approving this proposal; do not silently change the
four-hour rule or insert invented participation history.

Playing-side references:

- [BWF Laws of Badminton](https://system.bwfbadminton.com/documents/folder_1_81/Statutes/CHAPTER-4---RULES-OF-THE-GAME/SECTION%204.1-%20Laws%20of%20Badminton.pdf): one/two players on each side.
- [ITTF Table Tennis 101](https://www.ittf.com/2021/07/22/table-tennis-101/): singles/doubles formats, including pairs for doubles.
- [FIBA 3x3](https://about.fiba.basketball/en/our-sport/3x3-basketball) and [FIBA basketball](https://about.fiba.basketball/en/our-sport/basketball): three/five on-court players per side.
- [FIVB basic rules](https://www.fivb.com/volleyball/the-game/basic-rules/): six on-court players per side.
- [FIFA futsal introduction](https://fto.tickets.fifa.com/en/news/a-crash-course-in-futsal-rules): reference for a five-player side including a goalkeeper; the proposed outdoor campus football entry is a local adaptation.

The public [JSON proposal](../ops/starter-catalog.proposed.json) contains catalog
values only. The private full setup draft incorporates these proposed values and
the owner-supplied staff/campus details. Syntax validation or a proposal digest
does not approve the catalog, create accounts, or authorize writes/activation.

The owner has requested initial registration and lobby creation remain paused:
both flags are false in the private proposal. Those future settings have not been
written to the database; existing runtime gates remain closed. No registration
endpoint behavior has been changed by editing this proposal.
