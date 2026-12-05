"""Reconcile FlagOS 2.3 quality issues with organization project 13."""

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
            content{... on Issue{id url state stateReason assignees{totalCount}
              labels(first:100){nodes{name}}
              closedByPullRequestsReferences(first:50,includeClosedPrs:true){nodes{PR_FIELDS}}
            }}
            linked:fieldValueByName(name:"Linked pull requests"){
              ... on ProjectV2ItemFieldPullRequestValue{pullRequests(first:50){nodes{PR_FIELDS}}}
            }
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
    for issue in sorted(issues):
        item = items[issue]
        labels = {label["name"] for label in item["content"]["labels"]["nodes"]}
        if LABEL not in labels:
            continue
        priority = next((p for p in ("P0", "P1", "P2") if p in labels), None)
        for field, wanted in (("Status", desired_status(item, branches)), ("Priority", priority)):
            if (item[field.lower()] or {}).get("name") == wanted:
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
