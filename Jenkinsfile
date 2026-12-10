// vim: filetype=groovy

// Standalone pipeline for the AI4OS hub QA CI image (Dockerfile.ci in this
// repo). This file is the Jenkinsfile of the dedicated CI-image job; the
// module/Hub pipeline lives in Jenkinsfile.hub (fetched via the Remote File
// plugin).
//
// Tag policy (mirrors the master/staging job split used for the QA
// pipelines):
//   - master  build -> ai4os-hub-qa-ci:latest        (consumed by all module
//                                                       builds and QA stages)
//   - staging build -> ai4os-hub-qa-ci:staging       (staging verification)
//   - plus a :<tag>-sha-<short> traceability tag each time.
//
// The image is only built when Dockerfile.ci changed since the last
// successful build, or when the build is started by hand (Build Now,
// Rebuild or Replay, matched with the declarative `triggeredBy`
// condition) - the latter doubles as the force-republish path.
//
// Folder Properties plugin variables required (same as the module jobs):
//   AI4OS_REGISTRY             registry URL, used for docker.withRegistry
//   AI4OS_REGISTRY_REPOSITORY  repository prefix for the image name
// Registry credentials come from the Jenkins credential
// 'AIOS-registry-credentials', bound with credentials() as in
// Jenkinsfile.hub (not from a folder property).

docker_ids = []

/** Build the CI image for the current branch and queue it for push. */
def buildCiImage() {
    ci_tag = (env.BRANCH_NAME == 'master') ? 'latest' : env.BRANCH_NAME
    ci_image = "${docker_repository}/ai4os-hub-qa-ci:${ci_tag}"
    ci_image_sha = "${docker_repository}/ai4os-hub-qa-ci:${ci_tag}-sha-${env.GIT_COMMIT.take(7)}"
    docker.build(ci_image,
                 "--no-cache --force-rm -f Dockerfile.ci .")
    sh "docker tag ${ci_image} ${ci_image_sha}"
    docker_ids.add(ci_image)
    docker_ids.add(ci_image_sha)
}

pipeline {
    agent {
        label 'docker'
    }

    stages {
        stage('Docker: variable initialization') {
            environment {
                AI4OS_REGISTRY_CREDENTIALS = credentials('AIOS-registry-credentials')
            }
            steps {
                script {
                    withFolderProperties {
                        docker_registry = env.AI4OS_REGISTRY
                        docker_repository = env.AI4OS_REGISTRY_REPOSITORY
                    }
                    docker_registry_credentials = env.AI4OS_REGISTRY_CREDENTIALS
                    docker_ids = []
                    ciImageChanged = false
                }
            }
        }

        // Force-republish path: a build started by hand (Build Now, Rebuild
        // or Replay) always rebuilds and pushes the image. triggeredBy is the
        // declarative built-in cause condition - reliable, unlike Groovy
        // cause inspection inside the sandbox.
        stage('Docker: CI image build (manual)') {
            when {
                anyOf {
                    triggeredBy 'UserIdCause'
                    triggeredBy 'RebuildCause'
                    triggeredBy 'ReplayCause'
                }
            }
            steps {
                script {
                    echo "Manual build: republishing CI image"
                    buildCiImage()
                }
            }
        }

        // Automatic builds: only rebuild when Dockerfile.ci changed since
        // the previous successful build.
        stage('Docker: CI image change check') {
            when {
                not {
                    anyOf {
                        triggeredBy 'UserIdCause'
                        triggeredBy 'RebuildCause'
                        triggeredBy 'ReplayCause'
                    }
                }
            }
            steps {
                script {
                    try {
                        changed = sh(returnStdout: true,
                            script: "git diff --name-only HEAD ${env.GIT_PREVIOUS_SUCCESSFUL_COMMIT}").trim()
                    } catch (Exception e) {
                        changed = sh(returnStdout: true,
                            script: "git diff --name-only HEAD^ HEAD").trim()
                    }
                    if (changed.readLines().contains('Dockerfile.ci')) {
                        ciImageChanged = true
                    }
                    if (ciImageChanged) {
                        echo "Dockerfile.ci changed: building CI image"
                    } else {
                        echo "Dockerfile.ci unchanged since last successful build; skipping CI image build"
                    }
                }
            }
        }

        stage('Docker: CI image build (automatic)') {
            when {
                expression {ciImageChanged}
            }
            steps {
                script {
                    buildCiImage()
                }
            }
        }

        stage('Docker: CI image delivery to registry') {
            when {
                expression {docker_ids.size() > 0}
            }
            steps {
                script {
                    docker.withRegistry(docker_registry, docker_registry_credentials) {
                        docker_ids.each {
                            docker.image(it).push()
                        }
                    }
                }
            }
        }
    }

    post {
         always {
             script {
                 // Remove locally built images so they do not pile up on the agent
                 def registry_host = (docker_registry ?: '').replaceFirst('^https?://', '').tokenize('/')[0]
                 docker_ids.each {
                     sh "docker rmi -f ${it} || true"
                     if (registry_host) {
                         sh "docker rmi -f ${registry_host}/${it} || true"
                     }
                 }
            }
            cleanWs(cleanWhenNotBuilt: false,
                    deleteDirs: true,
                    disableDeferredWipeout: true,
                    notFailBuild: true)
        }
    }
}
