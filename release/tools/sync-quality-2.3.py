"""Reconcile FlagOS 2.3 quality issues with organization project 13."""

from datetime import datetime, timedelta, timezone
import json
import runpy
import subprocess
from pathlib import Path


OWNER = "flagos-ai"
LABEL = "flagos2.3"
PROJECT = 13
RELEASE = Path(__file__).resolve().parents[1]


def graphql(query, **variables):
    command = ["gh", "api", "graphql", "-f", f"query={query}"]
    for name, value in variables.items():
        if value is not None:
            command.extend(["-F" if isinstance(value, int) else "-f", f"{name}={value}"])
    return json.loads(subprocess.check_output(command))["data"]


def pages(fetch):
    cursor = None
    while True:
        connection = fetch(cursor)
        yield from connection["nodes"]
        if not connection["pageInfo"]["hasNextPage"]:
            return
        cursor = connection["pageInfo"]["endCursor"]


ISSUES = "issues(first:100,after:$issueCursor){nodes{id} pageInfo{hasNextPage endCursor}}"


def labeled_issues():
    # Enumerate the label's issue connection to include closed issues and avoid
    # the 1,000-result cap of organization-wide issue search.
    query = """query($owner:String!, $label:String!, $cursor:String, $issueCursor:String){
      organization(login:$owner){repositories(first:30,after:$cursor){
        nodes{name label(name:$label){ISSUES}} pageInfo{hasNextPage endCursor}
      }}
    }""".replace("ISSUES", ISSUES)
    repos = pages(lambda cursor: graphql(query, owner=OWNER, label=LABEL, cursor=cursor)
                  ["organization"]["repositories"])
    result = set()
    for repo in repos:
        if not repo["label"]:
            continue
        issues = repo["label"]["issues"]
        while True:
            result.update(issue["id"] for issue in issues["nodes"])
            if not issues["pageInfo"]["hasNextPage"]:
                break
            query_page = """query($owner:String!, $repo:String!, $label:String!, $issueCursor:String!){
              repository(owner:$owner,name:$repo){label(name:$label){ISSUES}}
            }""".replace("ISSUES", ISSUES)
            issues = graphql(query_page, owner=OWNER, repo=repo["name"], label=LABEL,
                             issueCursor=issues["pageInfo"]["endCursor"])["repository"]["label"]["issues"]
    return result


def project_items():
    query = """query($owner:String!, $number:Int!, $cursor:String){
      organization(login:$owner){projectV2(number:$number){
        items(first:50,after:$cursor,archivedStates:[ARCHIVED,NOT_ARCHIVED]){
          nodes{id isArchived
            content{... on Issue{id url state stateReason createdAt closedAt
              timelineItems(first:1,itemTypes:[ASSIGNED_EVENT]){nodes{...on AssignedEvent{createdAt}}}
              assignees{totalCount}
              labels(first:100){nodes{name}}
              closedByPullRequestsReferences(first:50,includeClosedPrs:true){nodes{PR_FIELDS}}
            }}
            linked:fieldValueByName(name:"Linked pull requests"){
              ... on ProjectV2ItemFieldPullRequestValue{pullRequests(first:50){nodes{PR_FIELDS}}}
            }
            resolution:fieldValueByName(name:"Resolution SLA"){...on ProjectV2ItemFieldSingleSelectValue{name}}
            owner:fieldValueByName(name:"Owner SLA"){...on ProjectV2ItemFieldSingleSelectValue{name}}
            status:fieldValueByName(name:"Status"){...on ProjectV2ItemFieldSingleSelectValue{name}}
            priority:fieldValueByName(name:"Priority"){...on ProjectV2ItemFieldSingleSelectValue{name}}
          } pageInfo{hasNextPage endCursor}
        }
      }}
    }""".replace("PR_FIELDS", "state baseRefName repository{nameWithOwner}")
    items = pages(lambda cursor: graphql(query, owner=OWNER, number=PROJECT, cursor=cursor)
                  ["organization"]["projectV2"]["items"])
    return {item["content"]["id"]: item for item in items if (item["content"] or {}).get("id")}


def rc_branches():
    parse_manifest = runpy.run_path(str(RELEASE / "tools/manage-release.py"))["parse_manifest"]
    branches = set()
    for manifest in sorted((RELEASE / "2.3").glob("release-2.3*rc*.yaml")):
        for repo in parse_manifest(manifest):
            name = repo["url"].removesuffix(".git").removeprefix("https://github.com/")
            branches.add((name.lower(), repo["branch"]))
    return branches


def desired_status(item, branches):
    issue = item["content"]
    current = (item["status"] or {}).get("name")
    if issue["state"] == "CLOSED":
        return "Deferred" if issue["stateReason"] == "NOT_PLANNED" else "Done"
    if issue["stateReason"] == "REOPENED" and current in ("Done", "Deferred"):
        current = None
    if current in ("Deferred", "Verification"):
        return current
    prs = issue["closedByPullRequestsReferences"]["nodes"]
    if item["linked"]:
        prs = prs + item["linked"]["pullRequests"]["nodes"]
    if any(pr["state"] == "MERGED" and
           (pr["repository"]["nameWithOwner"].lower(), pr["baseRefName"]) in branches for pr in prs):
        return "Verification"
    if any(pr["state"] in ("OPEN", "MERGED") for pr in prs):
        return "Fixing"
    if not issue["assignees"]["totalCount"]:
        return "Triage"
    return "Confirmed" if current in (None, "Triage", "Done") else current


# Mainland China public holidays and make-up workdays during this release cycle.
# https://www.gov.cn/zhengce/zhengceku/202411/content_6986383.htm
# https://www.gov.cn/zhengce/zhengceku/202511/content_7047091.htm
# https://www.gov.cn/zhengce/zhengceku/202611/content_7085102.htm
DAYS_OFF = set("""
2025-01-01 2025-01-28 2025-01-29 2025-01-30 2025-01-31 2025-02-03 2025-02-04 2025-04-04
2025-05-01 2025-05-02 2025-05-05 2025-06-02 2025-10-01 2025-10-02 2025-10-03 2025-10-06
2025-10-07 2025-10-08 2026-01-01 2026-01-02 2026-02-16 2026-02-17 2026-02-18 2026-02-19
2026-02-20 2026-02-23 2026-04-06 2026-05-01 2026-05-04 2026-05-05 2026-06-19 2026-09-25
2026-10-01 2026-10-02 2026-10-05 2026-10-06 2026-10-07 2027-01-01 2027-02-05 2027-02-08
2027-02-09 2027-02-10 2027-02-11 2027-02-12 2027-04-05 2027-05-03 2027-05-04 2027-05-05
2027-06-09 2027-09-15 2027-10-01 2027-10-04 2027-10-05 2027-10-06 2027-10-07
""".split())
WORKING_WEEKENDS = set("""
2025-01-26 2025-02-08 2025-04-27 2025-09-28 2025-10-11 2026-01-04 2026-02-14 2026-02-28
2026-05-09 2026-09-20 2026-10-10 2027-01-31 2027-02-14 2027-05-08 2027-09-26 2027-10-09
""".split())
BEIJING = timezone(timedelta(hours=8))


def local_time(timestamp):
    return datetime.fromisoformat(timestamp.replace("Z", "+00:00")).astimezone(BEIJING)


def after_workdays(start, count):
    due = start
    while count:
        due += timedelta(days=1)
        day = due.date().isoformat()
        if day in WORKING_WEEKENDS or (due.weekday() < 5 and day not in DAYS_OFF):
            count -= 1
    return due


def timeliness(issue, priority, now):
    if priority is None:
        return None, None
    start = local_time(issue["createdAt"])
    finish = local_time(issue["closedAt"]) if issue["closedAt"] else now
    due = (start + timedelta(hours=24) if priority == "P0"
           else after_workdays(start, 3 if priority == "P1" else 5))
    if issue["closedAt"]:
        resolution = "按期解决" if finish <= due else "超时解决"
    else:
        resolution = "时限内" if finish <= due else "已超时"
    if priority == "P2":
        return resolution, None

    # P1 should be assigned on the filing date, including weekend filings.
    def within_owner_target(when):
        if priority == "P0":
            return when <= start + timedelta(hours=2)
        return when.date() == start.date()

    assignments = issue["timelineItems"]["nodes"]
    if assignments:
        owner = "按时认领" if within_owner_target(local_time(assignments[0]["createdAt"])) else "超时认领"
    elif issue["assignees"]["totalCount"]:
        owner = "无认领时间"
    else:
        owner = "待认领" if within_owner_target(finish) else "超时未认领"
    return resolution, owner


def main():
    project = graphql("""query($owner:String!, $number:Int!){
      organization(login:$owner){projectV2(number:$number){id closed fields(first:50){nodes{
        ...on ProjectV2SingleSelectField{id name options{id name}}
      }}}}
    }""", owner=OWNER, number=PROJECT)["organization"]["projectV2"]
    if project["closed"]:
        print("Release quality project is closed. Skipping sync.")
        return
    fields = {f["name"]: f for f in project["fields"]["nodes"] if "name" in f}
    issues = labeled_issues()
    items = project_items()
    added = restored = updated = 0
    for issue in sorted(issues):
        if issue not in items:
            graphql("""mutation($project:ID!, $issue:ID!){
              addProjectV2ItemById(input:{projectId:$project,contentId:$issue}){item{id}}
            }""", project=project["id"], issue=issue)
            added += 1
        elif items[issue]["isArchived"]:
            graphql("""mutation($project:ID!, $item:ID!){
              unarchiveProjectV2Item(input:{projectId:$project,itemId:$item}){item{id}}
            }""", project=project["id"], item=items[issue]["id"])
            restored += 1
    if added or restored:
        items = project_items()

    branches = rc_branches()
    now = datetime.now(BEIJING)
    for issue in sorted(issues):
        item = items[issue]
        labels = {label["name"] for label in item["content"]["labels"]["nodes"]}
        if LABEL not in labels:
            continue
        priority = next((p for p in ("P0", "P1", "P2") if p in labels), None)
        status = desired_status(item, branches)
        updates = [("Status", "status", status), ("Priority", "priority", priority)]
        if status != "Deferred":
            resolution, owner = timeliness(item["content"], priority, now)
            updates.extend([("Resolution SLA", "resolution", resolution), ("Owner SLA", "owner", owner)])
        for field, key, wanted in updates:
            if (item[key] or {}).get("name") == wanted:
                continue
            command = ["gh", "project", "item-edit", "--project-id", project["id"],
                       "--id", item["id"], "--field-id", fields[field]["id"]]
            if wanted is None:
                command.append("--clear")
            else:
                option = next(o for o in fields[field]["options"] if o["name"] == wanted)
                command.extend(["--single-select-option-id", option["id"]])
            subprocess.run(command, check=True, stdout=subprocess.DEVNULL)
            updated += 1
    print(f"Matched {len(issues)} issues. Added {added}, restored {restored}, updated {updated} fields.")


if __name__ == "__main__":
    main()
