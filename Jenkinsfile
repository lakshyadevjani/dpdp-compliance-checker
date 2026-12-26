pipeline {
    agent any
    options { timeout(time: 30, unit: 'MINUTES'); timestamps() }
    stages {
        stage('Checkout') { steps { checkout scm } }
        stage('Build') {
            steps { script { if (isUnix()) { sh 'docker compose build' } else { bat 'docker compose build' } } }
        }
        stage('Integration tests') {
            steps { script { if (isUnix()) { sh 'docker compose run --rm backend python -m pytest -q tests' }
                             else { bat 'docker compose run --rm backend python -m pytest -q tests' } } }
        }
        stage('Frontend build') {
            steps { script { if (isUnix()) { sh 'docker compose run --rm --no-deps frontend npm run build' }
                             else { bat 'docker compose run --rm --no-deps frontend npm run build' } } }
        }
    }
}
