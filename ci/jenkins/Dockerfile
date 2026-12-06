# Jenkins controller for the delivery pipeline, with the Docker CLI and kubectl.
# The workflow .github/workflows/jenkins.yml runs it inside a GitHub Actions runner.
FROM docker:27.4.1-cli AS dockercli

FROM jenkins/jenkins:lts
USER root
COPY --from=dockercli /usr/local/bin/docker /usr/local/bin/docker
RUN curl -fsSLo /usr/local/bin/kubectl https://dl.k8s.io/release/v1.31.4/bin/linux/amd64/kubectl \
    && chmod +x /usr/local/bin/kubectl
RUN jenkins-plugin-cli --plugins \
    workflow-aggregator git credentials-binding configuration-as-code job-dsl \
    pipeline-stage-view pipeline-graph-view timestamper
ENV JAVA_OPTS="-Djenkins.install.runSetupWizard=false" \
    CASC_JENKINS_CONFIG=/var/jenkins_home/casc.yaml
COPY casc.yaml /var/jenkins_home/casc.yaml
# Root, so the pipeline can use the runner's Docker socket. The runner is thrown away after the run.
USER root
