# Architecture & mapping to the original documentation

This is a project of the Group 5 "Near By Workers" Python/Django + MySQL
project.
report (`docs/documentation/`) and screenshots (`docs/screenshots`).

## What came from where

|---|---|
| `table_Design.docx` | The six tables became the models in `workforceweb/models.py` |
| `Nearby_DFD.docx` (levels 0-3) | The Admin / Worker / Work Provider features and the views for them |
| `Screesnhots.docx` | URLs (`/Workforceweb/`, `/index`, `/admin`, `/client`, `/worker`), layout, nav, colours (#FDBE33 / #030F27), Poppins font, slogans |
| `SYSTEM SPECIFICATION.docx`, `Frontendbackend_python.docx` | Python + Django + MySQL, HTML/CSS/JS front end |
| `Form And Database design.docx` | Validation on every input, dropdowns for choices, clear error messages |
| `SYSTEM TESTING.docx` | Automated tests in `workforceweb/tests.py` |

## Data model

|  table | Model | Notes |
|---|---|---|
| WORKER | `WorkerProfile` | Login lives on Django's `User`; passwords are now hashed |
| Work Provider (User) | `ClientProfile` | Same |
| Works | `Work` | A job post by a client |
| Work Request | `WorkRequest` | Now links to both client and worker; wage = hours x hourly rate |
| Work_review | `WorkReview` | One review per side per completed job |
| Feedbacks | `Feedback` | Visible to the admin |

```mermaid
erDiagram
    USER ||--o| WORKERPROFILE : "is a"
    USER ||--o| CLIENTPROFILE : "is a"
    CLIENTPROFILE ||--o{ WORK : posts
    CLIENTPROFILE ||--o{ WORKREQUEST : sends
    WORKERPROFILE ||--o{ WORKREQUEST : receives
    WORK |o--o{ WORKREQUEST : "related to"
    WORKREQUEST ||--o{ WORKREVIEW : has
    USER ||--o{ WORKREVIEW : "writes / is reviewed in"
    USER ||--o{ FEEDBACK : sends
```

## Request lifecycle

`pending` -> worker **accepts** -> `accepted` -> client **marks completed** -> `completed` -> both sides may review.
A worker can also **reject** a pending request; a client can **cancel** a pending or accepted one.

## Choices that differ 

* **Plain-text passwords** (the old `password varchar`) are replaced by Django's salted hashing.
* **Phone numbers** are text, not `int` (an int loses leading zeros and `+`).
* **Database**: SQLite by default so it runs anywhere; MySQL still works via `DATABASE_URL`.
  backgrounds. Drop your own images into `static/` and edit `style.css` (`.s1`, `.s2`, `.s3`) if you want them back.
* "Nearby" matching is a text match on area/address, as the original had no map or geo data. A natural next step is storing coordinates and sorting by distance.
