# Cloud Storage maintenance request application
A cloud application for tracking maintenance issues in rental properties. Built for CS 6620
Foundations of cloud computing. 

This Application features two types of users. Renters and Property managers. Either party can submit an issues which gets put in the open issues category. Once an issues is open it is only moved to the closed issues category if both parties marked the issues closed. Otherwise it stays in the open issues category. 
If either party marks an issues open again that issues gets moved back to the open issues category. 

This application is all command line.

# Quick Start
Requires Docker Desktop and Python 3.12+
 
```bash
git clone https://github.com/augusthp/Found_of_cc_final_project.git
cd Found_of_cc_final_project
 
docker compose up            # LocalStack, then Terraform, then the API
```
 
Wait for the API to report it is serving on port 5000. Then, in a second
terminal:
 
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
 
python cli.py
```
 
`docker compose down` stops the server and shuts down all the containers.

 
## Tests
 
33 integration tests against real DynamoDB tables and a real S3 bucket.  LocalStack must be running and Terraform applied.
 
```bash
docker compose up -d
pytest -v
```
Github actions was set up to automatically run these tests as well as push the results to a slack channel each time a new change it pushed to github.

## Architecture
 
```
  cli.py                 server.py                    LocalStack
  ------                 ---------                    ----------
  menus,          HTTP   Flask REST API      boto3    DynamoDB "units"
  no state        --->   all business  --->           DynamoDB "issues"
                         logic                        S3 "issues-archive"
 
                         ^                            ^
                         |                            |
                    role travels in              provisioned by
                    X-User-Role header           terraform/
```

## Architecture Diagram (also in slides)

![architecture](archdiagram.png)
## API reference
 
Every endpoint except `/health` requires an `X-User-Role` header set to `pm` or
`renter`. Missing or unrecognized returns 401; a role that exists but is not
permitted returns 403.
 
| Method | Path | Role | Purpose |
|---|---|---|---|
| GET | `/health` | none | Liveness probe |
| GET | `/buildings` | either | List building names |
| POST | `/buildings` | pm | Create a building and its first unit |
| GET | `/buildings/<b>/units` | either | List units in a building |
| POST | `/buildings/<b>/units` | pm | Add a unit |
| GET | `/buildings/<b>/units/<u>/issues` | either | List issues, optional `?status=open\|closed` |
| POST | `/buildings/<b>/units/<u>/issues` | either | Open an issue |
| GET | `/buildings/<b>/units/<u>/issues/<id>` | either | Fetch one issue |
| PATCH | `/buildings/<b>/units/<u>/issues/<id>` | either | Set the caller's confirmation flag |
 
Building and unit names are lowercased and trimmed, so `Breakwater` and
`breakwater` are the same building.
 
### Examples
 
```bash
curl -X POST localhost:5000/buildings \
  -H "X-User-Role: pm" -H "Content-Type: application/json" \
  -d '{"building": "breakwater", "unit": "100"}'
 
curl -X POST localhost:5000/buildings/breakwater/units/100/issues \
  -H "X-User-Role: renter" -H "Content-Type: application/json" \
  -d '{"description": "leaky faucet"}'
 
curl -X PATCH localhost:5000/buildings/breakwater/units/100/issues/$ID \
  -H "X-User-Role: renter" -H "Content-Type: application/json" \
  -d '{"confirmed": true}'
```
"The POST returns the new issue's id, use it in the PATCH URL."

## Running without Docker

Useful if you want to inspect the Terraform resources directly. Requires
Terraform and the AWS CLI in addition to Docker and Python.

```bash
# 1. Start LocalStack
docker compose up -d localstack
until curl -sf http://localhost:4566/_localstack/health >/dev/null; do sleep 2; done

# 2. Provision the tables and bucket
cd terraform
terraform init
terraform apply
terraform output -raw api_environment > ../.env.local
cd ..

# 3. Start the API
source .env.local
python server.py

# 4. Run the client in another terminal
python cli.py
```

terraform apply has to run each session because docker compose down removes the containers and their data. Terraform refreshes state, sees the resources are gone, and recreates them.


## Design Decisions 
**Two tables.** A single-table design with overloaded keys is the
usual DynamoDB advice. Units and issues have different access patterns,
You have to have a unit before you can have an issue. So I created two tables, one to store units and buildings, one to store issues.

**User Role Enforcement**. Originally the renter and property manager role where enforced by function perameters. Each function in the command line interface took in the user role and checked to see if that type of user was allowed to use the function. I moved this to an HTTP header so the server decides.

**LocalStack is pinned to 4.4.0** because images from 2026.3.0 onward require an auth token and exit with code 55 without one. The AWS Terraform provider is held below 6.13.0 because 6.13+ polls DescribeTable for a WarmThroughput field LocalStack doesn't return, so table creation hangs and then fails even though the table exists.

## Future Features
There is really not much security with this program. If this was a real product it would need actual security. Right now anyone can log in as either user. There is no way to set up a user profile. 

A wanted feature I didn't have time to build is the ability for an issues to auto close after two weeks if only one part has marked the issues as closed. This prevents forgotten issues from being left open. right now if only one user marks an issues as closed it stays open indefinitely. 