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
source .env.local
pytest -v
```
Github actions was set up to automatically run these tests as well as push the results to a slack channel each time a new change it pushed to github.

## Design Decisions 
**Two tables.** A single-table design with overloaded keys is the
usual DynamoDB advice. Units and issues have different access patterns,
You have to have a unit before you can have an issue. So I created two tables, one to store units and buildings, one to store issues.

**User Role Enforcement**. Originally the renter and property manager role where enforced by function perameters. Each function in the command line interface took in the user role and checked to see if that type of user was allowed to use the function. I moved this to an HTTP header so the server decides.

## Future Features
There is really not much security with this program. If this was a real product it would need actual security. Right now anyone can log in as either user. There is no way to set up a user profile. 

A wanted feature I didn't have time to build is the ability for an issues to auto close after two weeks if only one part has marked the issues as closed. This prevents forgotten issues from being left open. right now if only one user marks an issues as closed it stays open indefinitely. 

 


