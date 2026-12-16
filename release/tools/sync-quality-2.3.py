"""Reconcile FlagOS 2.3 quality issues with organization project 13."""

from datetime import datetime, timedelta, timezone
import json
import os
import runpy
import subprocess
import time
from pathlib import Path


OWNER = "flagos-ai"
LABEL = "flagos2.3"
PROJECT = 13
RELEASE = Path(__file__).resolve().parents[1]

# Repository defaults from the SIG directory, release manifest and component FEPs. Omit disputed
# or unknown ownership; the project also allows issue-specific assignments.
REPOSITORY_SIG = {
    "flagattention": "sig-operator",
    "flagaudio": "sig-operator",
    "flagblas": "sig-operator",
    "flagcv": "sig-operator",
    "flagdnn": "sig-operator",
    "flagfft": "sig-operator",
    "flaggems": "sig-operator",
    "flaggems-sglang": "sig-operator",
    "flaggems-vllm": "sig-operator",
    "flagrand": "sig-operator",
    "flagsparse": "sig-operator",
    "flagtensor": "sig-operator",
    "flagmega": "sig-compiler",
    "flagprism": "sig-compiler",
    "flagtree-cpu": "sig-edge",
    "flagtree": "sig-compiler",
    "flagcx": "sig-network",
    "flagos-compressor": "sig-framework",
    "lightx2v-plugin-fl": "sig-framework",
    "sglang-plugin-fl": "sig-framework",
    "torch-fl": "sig-framework",
    "transformerengine-fl": "sig-framework",
    "verl-fl": "sig-framework",
    "vllm-plugin-fl": "sig-framework",
    "flagscale": "sig-training",
    "kernelgen": "sig-kernelgen",
    "kernelgenbench": "sig-kernelgen",
}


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


ITEM_FRAGMENT = """fragment QualityItem on ProjectV2Item {
  id isArchived
  content{... on Issue{id url state stateReason createdAt closedAt repository{name}
    timelineItems(first:1,itemTypes:[ASSIGNED_EVENT]){nodes{...on AssignedEvent{createdAt}}}
    assignees{totalCount}
    labels(first:100){nodes{name}}
    closedByPullRequestsReferences(first:50,includeClosedPrs:true){nodes{PR_FIELDS}}
  }}
  linked:fieldValueByName(name:"Linked pull requests"){
    ... on ProjectV2ItemFieldPullRequestValue{pullRequests(first:50){nodes{PR_FIELDS}}}
  }
  filed:fieldValueByName(name:"提单时间（北京时间）"){...on ProjectV2ItemFieldTextValue{text}}
  due:fieldValueByName(name:"解决截止（北京时间）"){...on ProjectV2ItemFieldTextValue{text}}
  elapsed:fieldValueByName(name:"已用小时"){...on ProjectV2ItemFieldNumberValue{number}}
  overdue:fieldValueByName(name:"超时小时"){...on ProjectV2ItemFieldNumberValue{number}}
  resolution:fieldValueByName(name:"Resolution SLA"){...on ProjectV2ItemFieldSingleSelectValue{name}}
  owner:fieldValueByName(name:"Owner SLA"){...on ProjectV2ItemFieldSingleSelectValue{name}}
  status:fieldValueByName(name:"Status"){...on ProjectV2ItemFieldSingleSelectValue{name}}
  sig:fieldValueByName(name:"SIG"){...on ProjectV2ItemFieldSingleSelectValue{name}}
  priority:fieldValueByName(name:"Priority"){...on ProjectV2ItemFieldSingleSelectValue{name}}
}""".replace("PR_FIELDS", "state baseRefName repository{nameWithOwner}")


def project_items():
    query = """query($owner:String!, $number:Int!, $cursor:String){
      organization(login:$owner){projectV2(number:$number){
        items(first:50,after:$cursor,archivedStates:[ARCHIVED,NOT_ARCHIVED]){
          nodes{...QualityItem} pageInfo{hasNextPage endCursor}
        }
      }}
    }""" + ITEM_FRAGMENT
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


def deadline(start, priority):
    if priority == "P0":
        return start + timedelta(hours=24)
    if priority in ("P1", "P2"):
        return after_workdays(start, 3 if priority == "P1" else 5)
    return None


def timeliness(issue, priority, start, finish, due):
    if due is None:
        return None, None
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


def update_fields(project_id, changes):
    # Bound request size. Each mutation sets an absolute value; a retry can
    # safely reconcile a partially applied batch from the current issue data.
    batch_size = 6
    for offset in range(0, len(changes), batch_size):
        variables = {}
        declarations = []
        mutations = []
        for index, (item_id, field_id, value) in enumerate(changes[offset:offset + batch_size]):
            key = f"input{index}"
            payload = {"projectId": project_id, "itemId": item_id, "fieldId": field_id}
            if value is None:
                op, input_type = "clearProjectV2ItemFieldValue", "ClearProjectV2ItemFieldValueInput"
            else:
                op, input_type = "updateProjectV2ItemFieldValue", "UpdateProjectV2ItemFieldValueInput"
                payload["value"] = value
            variables[key] = payload
            declarations.append(f"${key}:{input_type}!")
            mutations.append(f"field{index}:{op}(input:${key}){{projectV2Item{{id}}}}")
        query = "mutation(" + ",".join(declarations) + "){" + " ".join(mutations) + "}"
        body = json.dumps({"query": query, "variables": variables})
        for attempt in range(3):
            response = subprocess.run(["gh", "api", "graphql", "--input", "-"], text=True,
                                      input=body, capture_output=True)
            if response.returncode == 0:
                break
            if attempt == 2 or not any(code in response.stderr for code in ("HTTP 502", "HTTP 503", "HTTP 504")):
                raise RuntimeError(response.stderr)
            time.sleep(2 ** (attempt + 1))


def reconcile_membership(project_id, issue_id, item):
    if item is None:
        result = graphql("""mutation($project:ID!, $issue:ID!){
          addProjectV2ItemById(input:{projectId:$project,contentId:$issue}){
            item{...QualityItem}
          }
        }""" + ITEM_FRAGMENT, project=project_id, issue=issue_id)
        item = result["addProjectV2ItemById"]["item"]
    else:
        result = graphql("""mutation($project:ID!, $item:ID!){
          unarchiveProjectV2Item(input:{projectId:$project,itemId:$item}){
            item{...QualityItem}
          }
        }""" + ITEM_FRAGMENT, project=project_id, item=item["id"])
        item = result["unarchiveProjectV2Item"]["item"]

    if not item:
        raise RuntimeError(f"No card returned for issue {issue_id}")
    item_id = item["id"]
    for delay in (0, 1, 2, 4):
        if delay:
            time.sleep(delay)
            item = graphql("query($id:ID!){node(id:$id){...QualityItem}}" + ITEM_FRAGMENT,
                           id=item_id)["node"]
        if item and not item["isArchived"] and (item["content"] or {}).get("id") == issue_id:
            return item
    raise RuntimeError(f"Card {item_id} for issue {issue_id} is not readable yet")


def priority_from(labels):
    names = {name.upper() for name in labels}
    return next((p for p in ("P0", "P1", "P2") if p in names), None)


def priority_or_default(issue, labels):
    priority = priority_from(labels)
    if priority:
        return priority
    # Check the source again before adding P1; preserve all existing labels.
    path = "repos/" + issue["url"].removeprefix("https://github.com/")
    current = json.loads(subprocess.check_output(["gh", "api", path]))
    names = [label["name"] for label in current["labels"]]
    if LABEL not in names:
        return None
    priority = priority_from(names)
    if priority:
        return priority
    updated = json.loads(subprocess.check_output(["gh", "api", path + "/labels",
                                                  "-f", "labels[]=P1"]))
    priority = priority_from(label["name"] for label in updated)
    if not priority:
        raise RuntimeError("Default P1 label was not returned after adding it")
    return priority


def main():
    project = graphql("""query($owner:String!, $number:Int!){
      organization(login:$owner){projectV2(number:$number){id closed fields(first:50){nodes{
        ...on ProjectV2FieldCommon{id name dataType} ...on ProjectV2SingleSelectField{options{id name}}
      }}}}
    }""", owner=OWNER, number=PROJECT)["organization"]["projectV2"]
    if project["closed"]:
        print("Release quality project is closed. Skipping sync.")
        return
    fields = {f["name"]: f for f in project["fields"]["nodes"] if "name" in f}
    issues = labeled_issues()
    items = project_items()
    added = restored = 0
    changes = []
    failures = []
    details = []
    branches = rc_branches()
    now = datetime.now(BEIJING)
    for issue in sorted(issues):
        item = items.get(issue)
        try:
            if item is None or item["isArchived"]:
                new_card = item is None
                item = reconcile_membership(project["id"], issue, item)
                if new_card:
                    added += 1
                else:
                    restored += 1
            labels = {label["name"] for label in item["content"]["labels"]["nodes"]}
            if LABEL not in labels:
                continue
            priority = priority_or_default(item["content"], labels)
            if not priority:
                continue
        except (subprocess.CalledProcessError, RuntimeError) as error:
            failures.append((item or {}).get("content", {}).get("url", issue))
            print(f"::warning::Could not reconcile {failures[-1]}: {error}")
            continue
        status = desired_status(item, branches)
        updates = [("Status", "status", status), ("Priority", "priority", priority)]
        if item["sig"] is None:
            options = {o["name"] for o in fields["SIG"]["options"]}
            sig_labels = labels & options
            sig = None
            if len(sig_labels) == 1:
                sig = next(iter(sig_labels))
            elif not sig_labels:
                sig = REPOSITORY_SIG.get(item["content"]["repository"]["name"].lower())
            if sig:
                updates.append(("SIG", "sig", sig))
        if status != "Deferred":
            content = item["content"]
            start = local_time(content["createdAt"])
            finish = local_time(content["closedAt"]) if content["closedAt"] else now
            due = deadline(start, priority)
            resolution, owner = timeliness(content, priority, start, finish, due)
            elapsed_hours = round((finish - start).total_seconds() / 3600, 2)
            overdue_hours = round(max(0, (finish - due).total_seconds()) / 3600, 2) if due else None
            updates.extend([
                ("Resolution SLA", "resolution", resolution), ("Owner SLA", "owner", owner),
                ("提单时间（北京时间）", "filed", start.strftime("%Y-%m-%d %H:%M")),
                ("解决截止（北京时间）", "due", due.strftime("%Y-%m-%d %H:%M") if due else None),
                ("已用小时", "elapsed", elapsed_hours), ("超时小时", "overdue", overdue_hours),
            ])
        issue_details = []
        for field_name, key, wanted in updates:
            field = fields[field_name]
            kind = field["dataType"]
            property_name = {"SINGLE_SELECT": "name", "NUMBER": "number", "TEXT": "text"}[kind]
            if (item[key] or {}).get(property_name) == wanted:
                continue
            value = None
            if wanted is not None:
                if kind == "SINGLE_SELECT":
                    option = next(o for o in field["options"] if o["name"] == wanted)
                    value = {"singleSelectOptionId": option["id"]}
                else:
                    value = {property_name: wanted}
            changes.append((item["id"], field["id"], value))
            if kind == "SINGLE_SELECT":
                issue_details.append(f"{field_name} → {wanted or '—'}")
        if issue_details:
            details.append(f"- {item['content']['url']} · " + ", ".join(issue_details))
    update_fields(project["id"], changes)
    summary = (f"Matched {len(issues)} issues. Added {added}, restored {restored}, "
               f"updated {len(changes)} fields. Pending retry: {len(failures)}.")
    print(summary)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as report:
            print(summary, *details, *failures, sep="\n", file=report)
    if failures:
        raise RuntimeError("Pending issues will be retried on the next refresh: " + ", ".join(failures))


if __name__ == "__main__":
    main()
