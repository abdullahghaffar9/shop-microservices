pipeline {
    agent any

    parameters {
        string(name: 'CLEANUP_DELAY_MINUTES', defaultValue: '45',
               description: 'How long the application and Grafana stay up before cleanup')
    }
    triggers { githubPush() }
    options {
        timestamps()
        skipDefaultCheckout()
        buildDiscarder(logRotator(numToKeepStr: '10'))
        // A new push replaces a build that is still waiting to clean up. The running
        // version stays deployed, so the new one arrives as a rolling update.
        disableConcurrentBuilds(abortPrevious: true)
    }
    environment {
        DOCKERHUB_USER = 'abdullahghaffarr'
        COMPOSE = 'docker compose -p shoptest -f docker-compose.test.yml'
        PIP_NO_CACHE_DIR = '1'
        PIP_DISABLE_PIP_VERSION_CHECK = '1'
        PYTHONDONTWRITEBYTECODE = '1'
    }

    stages {
        stage('Code Fetch') {
            steps {
                script {
                    def source = checkout scm
                    def commit = sh(script: 'git rev-parse --short HEAD', returnStdout: true).trim()
                    env.IMAGE_TAG = "v${env.BUILD_NUMBER}-${commit}"
                    echo "Repository : ${source.GIT_URL}"
                    echo "Branch     : ${source.GIT_BRANCH}"
                    echo "Image tag  : ${env.IMAGE_TAG}"
                }
                sh 'git log -1 --stat && git status && echo "Checkout status: SUCCESS"'
            }
        }

        stage('Code Build') {
            failFast true
            matrix {
                axes { axis { name 'SERVICE'; values 'product-service', 'order-service', 'frontend' } }
                stages {
                    stage('Build service') {
                        agent { docker { image 'python:3.12-slim'; reuseNode true } }
                        steps {
                            dir(env.SERVICE) {
                                sh '''
                                    rm -rf .venv reports
                                    python -m venv .venv
                                    .venv/bin/pip install -r requirements-dev.txt
                                    .venv/bin/pip check
                                    .venv/bin/python -c "import ast; ast.parse(open('app.py').read())"
                                '''
                            }
                        }
                    }
                }
            }
        }

        stage('Unit Testing') {
            matrix {
                axes { axis { name 'SERVICE'; values 'product-service', 'order-service', 'frontend' } }
                stages {
                    stage('Test service') {
                        agent { docker { image 'python:3.12-slim'; reuseNode true } }
                        steps {
                            dir(env.SERVICE) {
                                sh '.venv/bin/python -m pytest -v -p no:cacheprovider --junitxml=reports/unit.xml'
                            }
                        }
                        post { always { junit "${env.SERVICE}/reports/unit.xml" } }
                    }
                }
            }
        }

        stage('Docker Images') {
            steps {
                script {
                    def services = ['product-service', 'order-service', 'frontend']
                    def images = services.collect { name ->
                        docker.build("${env.DOCKERHUB_USER}/shop-${name}:${env.IMAGE_TAG}",
                                     "--build-arg APP_VERSION=${env.IMAGE_TAG} ${name}")
                    }
                    docker.withRegistry('', 'dockerhub-creds') {
                        images.each { image ->
                            image.push()
                            image.push('latest')
                        }
                    }
                }
            }
        }

        stage('Functional Testing') {
            stages {
                stage('Start test copy') {
                    steps { sh '$COMPOSE up -d --wait' }
                }
                stage('Selenium tests') {
                    agent {
                        docker { image 'python:3.12-slim'; args '--network shoptest_default'; reuseNode true }
                    }
                    steps {
                        dir('functional-tests') {
                            sh '''
                                rm -rf .venv reports
                                python -m venv .venv
                                .venv/bin/pip install -q -r requirements.txt
                                .venv/bin/python -m pytest -v -p no:cacheprovider \
                                    --junitxml=reports/functional.xml \
                                    --html=reports/functional.html --self-contained-html
                            '''
                        }
                    }
                    post {
                        always {
                            junit 'functional-tests/reports/functional.xml'
                            publishHTML(target: [reportName: 'Functional Test Report',
                                reportDir: 'functional-tests/reports', reportFiles: 'functional.html',
                                keepAll: true, alwaysLinkToLastBuild: true, allowMissing: true])
                            archiveArtifacts artifacts: 'functional-tests/reports/screenshots/*.png',
                                             allowEmptyArchive: true
                        }
                    }
                }
            }
            post {
                failure { sh '$COMPOSE logs --tail 50 || true' }
                always { sh '$COMPOSE down -v' }
            }
        }

        stage('Kubernetes Deployment') {
            steps {
                sh 'scripts/deploy.sh "$DOCKERHUB_USER" "$IMAGE_TAG"'
                sh 'kubectl -n shop get deployments,pods,services,hpa,pvc -o wide && kubectl get pv'
                retry(10) {
                    sh 'sleep 3; curl -fsS http://localhost:30080/healthz | grep "$IMAGE_TAG"'
                }
                sh 'curl -fsS -o /dev/null http://localhost:30080/ && curl -fsS -o /dev/null http://localhost:30080/orders'
            }
        }

        stage('Prometheus and Grafana') {
            steps {
                sh 'scripts/deploy-monitoring.sh'
                retry(10) {
                    sh '''sleep 6; curl -fsS -G http://localhost:30090/api/v1/query \
                          --data-urlencode 'query=count by (job) (up == 1)' | tee /dev/stderr | grep shop-services'''
                }
                sh 'curl -fsS http://localhost:30300/api/health'
            }
        }

        stage('Cleanup') {
            steps {
                echo "Application, Prometheus and Grafana stay up for ${params.CLEANUP_DELAY_MINUTES} minutes."
                sleep time: params.CLEANUP_DELAY_MINUTES.toInteger(), unit: 'MINUTES'
                sh 'scripts/cleanup.sh "$DOCKERHUB_USER"'
            }
        }
    }
}
