# Jenkins local verification

Configure a Jenkins agent with Docker and Docker Compose and point the pipeline to the repository's root Jenkinsfile.
It builds both images, runs backend tests and builds the frontend. A nonzero test or build exit marks the pipeline as failed.
No deployment is performed, and no database volumes are deleted.

The GitHub Actions workflow is the primary automated verification path for this repository. Jenkins execution has not been independently validated.
