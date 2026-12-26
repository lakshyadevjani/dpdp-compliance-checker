pipeline {
    agent any
    options { timeout(time: 30, unit: 'MINUTES'); timestamps() }
    stages {
        stage('Checkout') { steps { checkout scm } }
        stage('Container and release validation') {
            steps { sh 'bash scripts/verify-release.sh' }
        }
    }
}
