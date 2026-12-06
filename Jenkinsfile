/*
 ==============================================================================
                          Jenkinsfile (Declarative Pipeline)
                               idea-validator SaaS
 ==============================================================================

 ARCHITECTURE & VPS RUNNER NOTES:
 ---------------------------------
 1. Centralized CI/CD Execution:
    - This Jenkins pipeline runs directly on the remote Linux VPS (Debian/Ubuntu)
      where Docker Engine and kubectl are pre-installed.
    - Developer machines do NOT require Docker or kubectl installed locally.
      All image builds, vulnerability checks, tests, and deployments happen
      transparently on the VPS via this Jenkins pipeline.

 2. Running Jenkins in Docker on the VPS:
    To run Jenkins on the VPS with access to host Docker daemon and Kubernetes:
    ```bash
    # Create persistent Jenkins home volume
    docker volume create jenkins_home

    # Run Jenkins container with Docker socket mount & host network/k8s config
    docker run -d \
      --name jenkins \
      --restart=always \
      -p 8080:8080 -p 50000:50000 \
      -v jenkins_home:/var/jenkins_home \
      -v /var/run/docker.sock:/var/run/docker.sock \
      -v $(which docker):/usr/bin/docker \
      -v $(which kubectl):/usr/local/bin/kubectl \
      -v ~/.kube:/root/.kube:ro \
      --group-add $(stat -c '%g' /var/run/docker.sock) \
      jenkins/jenkins:lts
    ```
    - Kubeconfig Credential: Add your VPS ~/.kube/config to Jenkins via
      Manage Jenkins -> Credentials -> Stored in Jenkins -> Secret file
      (Credential ID: `kubeconfig-credential`). Alternatively, if mounted directly
      into the container as above, Jenkins uses host kubeconfig automatically.

 3. SCM Polling Configuration:
    - In Jenkins Pipeline Job Configuration -> Build Triggers:
      Select "Poll SCM" with Schedule: `H/2 * * * *` (polls repository every 2 mins).
    - Or use GitHub Webhook pointing to `http://<VPS_IP>:8080/github-webhook/`.

 4. Zero-Downtime Rollback Procedure:
    If a smoke test or production health check fails after deployment:
    ```bash
    # View rollout history for any deployment
    kubectl rollout history deployment/gateway -n idea-validator

    # Undo last deployment (rollback to previous working revision)
    kubectl rollout undo deployment/gateway -n idea-validator

    # Or rollback all services in the namespace:
    for deploy in gateway kb analyst ideation validators scorer verdict critic agentops orchestrator ui; do
      kubectl rollout undo deployment/$deploy -n idea-validator
    done
    ```
 ==============================================================================
*/

pipeline {
    agent any

    triggers {
        // Nightly evaluation run at 02:00 AM UTC
        cron('0 2 * * *')
        // Poll SCM every 2 minutes for new commits on main
        pollSCM('H/2 * * * *')
    }

    parameters {
        booleanParam(name: 'RUN_EVAL', defaultValue: false, description: 'Run the evaluation Job now')
        string(name: 'REGISTRY', defaultValue: 'ghcr.io/usmanazhar3105', description: 'Registry host and namespace for the images')
        string(name: 'APP_URL', defaultValue: 'http://localhost', description: 'Address of the Ingress of the test cluster')
        booleanParam(name: 'TEST_CLUSTER', defaultValue: false, description: 'Small test cluster only: lower the CPU and memory requests')
    }

    environment {
        NAMESPACE = 'idea-validator'
        // The ingress address of the test cluster.
        APP_URL = "${params.APP_URL}"
        // Registry login (user name and token) from the Jenkins credentials store.
        REGISTRY_CRED = credentials('REGISTRY_URL') // Provides REGISTRY_CRED_USR and REGISTRY_CRED_PSW
        // Where the images go, for example ghcr.io/<owner>.
        REGISTRY_HOST = "${params.REGISTRY}"
    }

    stages {
        stage('Checkout') {
            steps {
                echo "Checking out source code from Git repository..."
                checkout scm
                script {
                    env.SHORT_SHA = sh(returnStdout: true, script: 'git rev-parse --short=7 HEAD').trim()
                    echo "Current deployment commit: ${env.SHORT_SHA}"
                }
            }
        }

        stage('Build') {
            steps {
                script {
                    env.SERVICES = 'gateway ui orchestrator scouts tools kb analyst ideation validators scorer verdict critic agentops ingestion'
                }
                sh '''
                    set -e
                    for svc in $SERVICES; do
                        dir=services/$svc
                        [ -d "$dir" ] || dir=jobs/$svc
                        docker build --label "org.opencontainers.image.source=${GIT_URL%.git}"                             -t $REGISTRY_HOST/idea-validator-$svc:$SHORT_SHA "$dir"
                    done
                '''
            }
        }

        stage('Push') {
            steps {
                // Single quotes: the shell reads the secret, Groovy never puts it in the command text.
                sh '''
                    set -e
                    # docker login takes the host only, for example ghcr.io.
                    echo "$REGISTRY_CRED_PSW" | docker login "${REGISTRY_HOST%%/*}" -u "$REGISTRY_CRED_USR" --password-stdin
                    for svc in $SERVICES; do
                        docker push $REGISTRY_HOST/idea-validator-$svc:$SHORT_SHA
                    done
                '''
            }
        }

        stage('Deploy') {
            steps {
                // The app-secrets Secret is created once by hand, never from the repository.
                sh '''
                    set -e
                    rm -rf .deploy && mkdir .deploy
                    cp -r k8s config rubrics jobs eval kustomization.yaml .deploy/
                    if [ "$TEST_CLUSTER" = "true" ]; then
                        echo "Test cluster: lowering the requests (ci/jenkins/test-cluster-requests.yaml)."
                        cat ci/jenkins/test-cluster-requests.yaml >> .deploy/kustomization.yaml
                    fi
                    for svc in $SERVICES; do
                        sed -i "/name: idea-validator-$svc$/{n;s|newTag: .*|newName: $REGISTRY_HOST/idea-validator-$svc\\n    newTag: $SHORT_SHA|}" .deploy/kustomization.yaml
                    done
                    kubectl apply -k .deploy
                    for deploy in $(kubectl get deployments -n $NAMESPACE -o name); do
                        kubectl rollout status $deploy -n $NAMESPACE --timeout=300s
                    done
                '''
            }
        }

        stage('Smoke') {
            steps {
                sh '''
                    set -e
                    api=$APP_URL/api
                    curl -fsS --retry 5 --retry-delay 3 $api/health
                    email="smoke_${SHORT_SHA}_$BUILD_NUMBER@example.com"
                    password="Smoke-$(head -c 12 /dev/urandom | od -An -tx1 | tr -d ' \\n')"
                    json='Content-Type: application/json'
                    curl -fsS -X POST $api/auth/register -H "$json" -d "{\\"email\\":\\"$email\\",\\"password\\":\\"$password\\"}" > /dev/null
                    token=$(curl -fsS -X POST $api/auth/login -H "$json" -d "{\\"email\\":\\"$email\\",\\"password\\":\\"$password\\"}" | sed 's/.*"access_token":"\\([^"]*\\)".*/\\1/')
                    curl -fsS -X PUT $api/profile -H "$json" -H "Authorization: Bearer $token" -d '{"goal":"portfolio","hours_per_week":10,"weeks_available":8}' > /dev/null
                    run=$(curl -fsS -X POST $api/validate -H "$json" -H "Authorization: Bearer $token" -d '{"title":"Index advisor","description":"Warns developers about queries that run without an index."}')
                    echo "$run" | grep -q '"run_id"'
                '''
            }
        }

        stage('Eval') {
            when {
                // Nightly (timer) or on request
                anyOf {
                    triggeredBy 'TimerTrigger'
                    expression { return params.RUN_EVAL }
                }
            }
            steps {
                sh '''
                    set -e
                    kubectl delete job idea-validator-eval-job -n $NAMESPACE --ignore-not-found=true
                    kubectl apply -f k8s/eval-job.yaml
                    # The script compares with the baseline and sets the exit code.
                    for i in $(seq 1 180); do
                        state=$(kubectl get job idea-validator-eval-job -n $NAMESPACE -o jsonpath='{.status.succeeded}/{.status.failed}')
                        [ "$state" = "/" ] || break
                        sleep 10
                    done
                    kubectl logs job/idea-validator-eval-job -n $NAMESPACE
                    [ "$state" = "1/" ]
                '''
            }
        }
    }

    post {
        failure {
            echo 'Pipeline failed. If the new version was already applied: kubectl rollout undo deployment/<name> -n idea-validator'
        }
        success {
            echo 'Pipeline succeeded — new version successfully promoted.'
        }
    }
}
