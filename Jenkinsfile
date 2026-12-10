// vim: filetype=groovy

/** Return the given URL with any trailing slash removed. */
def stripTrailingSlash(String url) {
    return url.endsWith('/') ? url[0..-2] : url
}

@NonCPS
def normalizeRepoUrl(String url) {
    def normalized = url.trim().toLowerCase()
    normalized = normalized.replaceAll(/\/+$/, '')
    normalized = normalized.replaceAll(/\.git$/, '')
    return normalized
}

/** Return true if repoUrl is listed (exact match) as a submodule url in the given .gitmodules content. */
@NonCPS
def isHubModule(String gitmodules, String repoUrl) {
    def target = normalizeRepoUrl(repoUrl)
    return gitmodules.readLines().any { line ->
        def parts = line.split('=', 2)
        // parts.size() == 2 short-circuits before parts[1] is accessed, so the
        // index access is safe despite the heuristic false positive (S5443).
        parts.size() == 2 && parts[0].trim() == 'url' && normalizeRepoUrl(parts[1]) == target // NOSONAR
    }
}

/**
 * Return the parent DOI of the first Zenodo record (search API hits) whose
 * related identifiers point to repoUrl, as created by the Zenodo GitHub
 * integration (e.g. https://github.com/<org>/<repo>/tree/<tag>), or null.
 */
@NonCPS
def findZenodoParentDoi(hits, String repoUrl) {
    def target = normalizeRepoUrl(repoUrl)
    for (hit in (hits instanceof List ? hits : [])) {
        def parentDoi = hit?.links?.parent_doi
        def related = hit?.metadata?.related_identifiers
        if (!(parentDoi instanceof String) || !(related instanceof List)) {
            continue
        }
        for (rel in related) {
            def identifier = normalizeRepoUrl(String.valueOf(rel?.identifier))
            if (identifier == target || identifier.startsWith(target + "/")) {
                return parentDoi
            }
        }
    }
    return null
}

/**
 * Execute a pre-built curl command and validate the HTTP response status.
 * Errors the build if the status code is not 200 or 201.
 * NOTE: curlCmd must be constructed with single-quoted credential references
 * to prevent unsafe Groovy interpolation of secrets into the shell command.
 */
def curlAndValidate(String curlCmd, String endpoint) {
    def response = sh(returnStdout: true, script: curlCmd).trim()
    def statusCode = sh(returnStdout: true, script: "echo '${response}' |grep HTTP | awk '{print \$2}'").trim().toInteger()
    if (statusCode != 200 && statusCode != 201) {
        error("Returned status code = ${statusCode} when calling ${endpoint}")
    }
}


def projectConfig

pipeline {
    agent {
        label 'docker'
    }

    environment {
        // Remove .git from the GIT_URL link
        REPO_URL = "${env.GIT_URL.endsWith(".git") ? env.GIT_URL[0..-5] : env.GIT_URL}"
        REPO_NAME = "${REPO_URL.tokenize('/')[-1]}"
        // Get list of AI4OS Hub repositories from "modules-catalog/.gitmodules"
        MODULES_CATALOG_URL = "https://raw.githubusercontent.com/ai4os-hub/modules-catalog/master/.gitmodules"
        MODULES = sh (returnStdout: true, script: "curl -s ${MODULES_CATALOG_URL}").trim()
        METADATA_FILE = "ai4-metadata.yml"
    }

    stages {
        // All stages that only apply to AI4OS Hub modules (repositories
        // listed in modules-catalog/.gitmodules). The QA repo's own
        // master/staging jobs skip this whole block. Inner stages keep
        // their own finer-grained 'when' conditions (branch, needBuild, PR).
        stage('Module QA (hub modules only)') {
            when {
                expression {isHubModule(env.MODULES, env.REPO_URL)}
            }

            stages {

                stage('Metadata: AI4OS QA stage') {
                    parallel {

                        stage('Metadata: metadata V2 validation (YAML)') {
                            agent {
                                docker {
                                    image 'ai4oshub/ci-images:python3.12'
                                }
                            }
                            steps {
                                script {
                                    if (!fileExists(env.METADATA_FILE)) {
                                        error("${env.METADATA_FILE} file not found in the repository")
                                    }
                                }
                                script {
                                    sh "ai4-metadata validate --metadata-version 2.0.0 ${env.METADATA_FILE}"
                                }
                            }
                        }

                        stage("Metadata: license validation") {
                            steps {
                                script {
                                    // Check if LICENSE file is present in the repository
                                    if (!fileExists("LICENSE")) {
                                        error("LICENSE file not found in the repository")
                                    }
                                }
                            }
                        }
                    }
                }

                stage("Check: if only metadata files have changed") {
                    steps {
                        script {
                            // Check if only metadata files have been changed

                            // Get the list of changed files. We need to check if the
                            // change only affects metadata files but not only with
                            // previous commit, but with previos successful commit
                            // See https://github.com/ai4os/ai4os-hub-qa/issues/16
                            // If GIT_PREVIOUS_SUCCESSFUL_COMMIT fails
                            // (e.g. First time build, commits were rewritten by user),
                            // we fallback to last commit

                            needBuild = true
                            changedFiles = ""

                            try {
                                changedFiles = sh (returnStdout: true, script: "git diff --name-only HEAD ${env.GIT_PREVIOUS_SUCCESSFUL_COMMIT}").trim()
                            } catch (Exception exa) {
                                println("[WARNING] Exception: " + exa.toString())
                                println("[INFO] Considering changes only in the last commit..")
                                try {
                                    changedFiles = sh (returnStdout: true, script: "git diff --name-only HEAD^ HEAD").trim()
                                } catch (Exception exb) {
                                    println("[WARNING] Exception: " + exb.toString())
                                    // check if we deal with the initial commit / first commit
                                    repoCommits = sh (returnStdout: true, script: "git rev-list HEAD --count").trim()
                                    if (repoCommits.toInteger() == 1) {
                                        println("============================ [WARNING] ============================")
                                        println(" It seems this is your FIRST / INITIAL commit")
                                        println(" We run only basic tests. Please, consider further updating the code")
                                        println("============================ [WARNING] ============================")
                                        changedFiles = ""
                                        needBuild = false
                                    }
                                }
                            }

                            // we need to check here if the change only affects any of the metadata files, but not the code
                            // we can't use "git diff --name-only HEAD^ HEAD" as it will return all files changed in the commit
                            // we need to check if the metadata files are present in the list of changed files

                            // Check if metadata files are present in the list of changed files
                            if (changedFiles.contains(env.METADATA_FILE)) {
                                // Convert to an array and pop items
                                changedFiles = changedFiles.tokenize()
                                changedFiles.removeAll([env.METADATA_FILE])
                                // now check if the list is empty
                                if (changedFiles.size() == 0) {
                                    needBuild = false
                                }
                            }
                        }
                    }
                }

                // Let's run the module's own tests (hub-ci tox env) for all repos
                // Module tests and the EVERSE resqui indicators are independent
                // (resqui only reads the repository on GitHub), so run them in
                // parallel to cut wall-clock time.
                parallel {

                    stage("Tests: hub-ci") {
                        when {
                            anyOf {
                                expression {needBuild}
                                triggeredBy 'UserIdCause'
                            }
                        }
                        agent {
                            docker {
                                image 'ai4oshub/ci-images:python3.12'
                            }
                        }
                        steps {
                            script {
                                checkout scm

                                // --- Detect the hub-ci tox env ---
                                if (!fileExists("tox.ini")) {
                                    unstable("No tox.ini found: no tests were run for this module. " +
                                             "Add a [testenv:hub-ci] to your tox.ini so the hub QA pipeline can verify your module " +
                                             "(see docs/module-tests.md in ai4os/ai4os-hub-qa).")
                                    return
                                }

                                // Check that a [testenv:hub-ci] section exists in tox.ini
                                def hasHubCi = sh(script: "grep -c '^\\[testenv:hub-ci\\]' tox.ini", returnStdout: true).trim() == "1"
                                if (!hasHubCi) {
                                    unstable("tox.ini has no [testenv:hub-ci]: no tests were run for this module. " +
                                             "Add a [testenv:hub-ci] env (see docs/module-tests.md in ai4os/ai4os-hub-qa).")
                                    return
                                }

                                // --- Run the module's hub-ci tests ---
                                // The stage fails if tox fails (the module declares a hub-ci env, so tests must pass).
                                sh "tox -e hub-ci"
                            }
                        }
                        post {
                            always {
                                script {
                                    // Publish reports only if the module produced them.
                                    // allowMissing: true keeps the stage green when a
                                    // report is absent (e.g. the env skips coverage).
                                    if (fileExists("flake8.log")) {
                                        recordIssues(enabledForFailure: false,
                                                     tools: [flake8(pattern: 'flake8.log',
                                                             name: 'PEP8 report',
                                                             id: "flake8_pylint")])
                                    }
                                    if (fileExists("htmlcov/index.html")) {
                                        publishHTML(allowMissing: true,
                                                 alwaysLinkToLastBuild: false,
                                                 keepAll: true,
                                                 reportDir: "htmlcov",
                                                 reportFiles: 'index.html',
                                                 reportName: 'Coverage report',
                                                 reportTitles: '')
                                    }
                                    if (fileExists("bandit/index.html")) {
                                        publishHTML(allowMissing: true,
                                                 alwaysLinkToLastBuild: false,
                                                 keepAll: true,
                                                 reportDir: "bandit",
                                                 reportFiles: 'index.html',
                                                 reportName: 'Bandit report',
                                                 reportTitles: '')
                                    }
                                }
                            }
                        }
                    }

                    // EVERSE software quality indicators via resqui (report-only).
                    // Port of the steps in BiodataAnalysisGroup/eosc-arena-software-quality-action:
                    // install resqui in an isolated venv, run the 14 default indicators
                    // (RSFC + OpenSSF Scorecard plugins, both docker-run by resqui itself
                    // with pinned images), archive the JSON/Markdown reports. Never fails
                    // the build: failures are reported in the console and the archived
                    // resqui_summary.json/md.
                    stage('Quality: resqui indicators') {
                        options {
                            timeout(time: 30, unit: 'MINUTES')
                        }
                        when {
                            not {
                                changeRequest()  // plugins resolve the repo on GitHub; skip PRs
                            }
                        }
                        agent {
                            docker {
                                image 'ai4oshub/ci-images:python3.12'
                                // The stage runs on the 'docker' agent, so docker is
                                // available for resqui's RSFC and Scorecard plugin containers.
                            }
                        }
                        environment {
                            GITHUB_TOKEN = credentials('github-ai4os-hub')
                            // Pinned like the action's resqui-version input
                            RESQUI_VERSION = 'v0.2.0+biodata.2'
                        }
                        steps {
                            script {
                                checkout scm
                                // This repo provides resqui/default.json (the 14-indicator set)
                                dir("_ai4os-hub-qa") {
                                    git branch: 'staging',
                                        url: 'https://github.com/ai4os/ai4os-hub-qa'
                                }
                                def outputDir = "resqui-report"
                                // Keep the venv outside the workspace: 'checkout scm' may
                                // clean the workspace between stages.
                                def venv = "/tmp/resqui-venv-${env.BUILD_NUMBER}"
                                def resquiBin = "${venv}/bin/resqui"

                                // Install resqui in an isolated venv (never touches the system python)
                                sh "python3 -m venv ${venv} && " +
                                   "${venv}/bin/python -m pip install --quiet --upgrade pip && " +
                                   "${venv}/bin/python -m pip install --quiet " +
                                   "git+https://github.com/BiodataAnalysisGroup/QualityPipelines.git@${env.RESQUI_VERSION}"

                                // Report-only: run without --fail-on and swallow the exit
                                // code so the archived reports and console output are kept.
                                sh "mkdir -p ${outputDir}"
                                def rc = withEnv(["RESQUI_GITHUB_TOKEN=${env.GITHUB_TOKEN}"]) {
                                    sh(script: "${resquiBin} " +
                                        "-u '${env.REPO_URL}' " +
                                        "-c '${env.WORKSPACE}/_ai4os-hub-qa/resqui/default.json' " +
                                        "-o ${outputDir}/resqui_summary.json " +
                                        "--md ${outputDir}/resqui_summary.md " +
                                        "-t \"\$RESQUI_GITHUB_TOKEN\" || true",
                                       returnStatus: true)
                                }
                                if (rc != 0) {
                                    echo "[WARNING] resqui exited with code ${rc}; see console and resqui-report/ for details (report-only, build not failed)"
                                }

                                archiveArtifacts(artifacts: 'resqui-report/*',
                                                 allowEmptyArchive: true)
                                sh "rm -rf ${venv}"
                            }
                        }
                    }

                } // end parallel (hub-ci + resqui)

                stage("Docker: build and delivery stage") {
                    when {
                        anyOf {
                            branch 'cicd'
                            branch 'main'
                            branch 'master'
                            branch 'test'
                            branch 'dev'
                            branch 'release/*'
                        }
                        anyOf {
                            expression {needBuild}
                            triggeredBy 'UserIdCause'
                        }
                    }

                    stages {
                        stage("Docker: variable initialization") {
                            environment {
                                AI4OS_REGISTRY_CREDENTIALS = credentials('AIOS-registry-credentials')
                            }
                            steps {
                                script {
                                    withFolderProperties{
                                        docker_registry = env.AI4OS_REGISTRY
                                        docker_repository = env.AI4OS_REGISTRY_REPOSITORY
                                    }
                                    docker_ids = []

                                    docker_registry_credentials = env.AI4OS_REGISTRY_CREDENTIALS

                                    // Check here if variables exist
                                }
                            }
                        }

                        stage('Docker: images build') {
                            steps {
                                checkout scm

                                script {
                                    // define docker tag depending on the branch/release
                                    if ( env.BRANCH_NAME.startsWith("release/") ) {
                                        docker_tag = env.BRANCH_NAME.drop(8)
                                    }
                                    else if ( env.BRANCH_NAME in ['master', 'main'] ) {
                                        docker_tag = "latest"
                                    }
                                    else {
                                        docker_tag = env.BRANCH_NAME
                                    }
                                    docker_tag = docker_tag.toLowerCase()

                                    image_name = env.REPO_NAME
                                    // get docker image name from ai4-metadata.yml
                                    //meta = readYAML file: env.METADATA_FILE
                                    //image_name = meta["links"]["docker_image"].split("/")[1]

                                    // use preconfigured in Jenkins docker_repository
                                    // XXX may confuse users? (e.g. expect xyz/myimage, but we push to ai4hub/myimage)
                                    image = docker_repository + "/" + image_name + ":" + docker_tag

                                    // build docker images
                                    // by default we expect Dockerfile name and location in the git repo root
                                    def dockerfile = "Dockerfile"
                                    def base_cpu_tag = ""
                                    def base_gpu_tag = ""
                                    def build_cpu_tag = false
                                    def build_gpu_tag = false
                                    // try to load constants if defined in user's repository ($jenkinsconstants_file has to be in the repo root)
                                    jenkinsconstants_file = "JenkinsConstants.groovy"
                                    try {
                                        def constants = load jenkinsconstants_file
                                        // $jenkinsconstants_file may have all constants or only "dockefile" or only both base_cpu|gpu_tag:
                                        try {
                                            dockerfile = constants.dockerfile
                                        } catch (e) {}
                                        // let's define that if used, both "base_cpu_tag" && "base_gpu_tag" are required:
                                        try {
                                            base_cpu_tag = constants.base_cpu_tag
                                        } catch (e) {}
                                        try {
                                            base_gpu_tag = constants.base_gpu_tag
                                        } catch (e) {}
                                        if (!base_cpu_tag && !base_gpu_tag) {
                                            throw new Exception("Neither \"base_cpu_tag\" nor \"base_gpu_tag\" is defined. Using default tag from ${dockerfile}")
                                        }
                                        if (!base_cpu_tag || !base_gpu_tag) {
                                            throw new Exception("Check ${jenkinsconstants_file}: If separate tags for CPU and GPU are needed, both \"base_cpu_tag\" and \"base_gpu_tag\" are required!")
                                        }
                                        // if no Exception so far, allow building "-cpu" and "-gpu" versions
                                        build_cpu_tag = true
                                        build_gpu_tag = true
                                    } catch (err) {
                                        // if $jenkinsconstants_file not found or one of base_cpu|gpu_tag is not defined or none of them, build docker image with default params
                                        println("[WARNING] Exception: ${err}")
                                        println("[INFO] Using default parameters for Docker image building. Using ${env.BRANCH_NAME} branch")
                                        image_id = docker.build(image,
                                                                "--no-cache --force-rm --build-arg branch=${env.BRANCH_NAME} -f ${dockerfile} .")
                                    }
                                    // build "-cpu" image, if configured
                                    if (build_cpu_tag) {
                                        image_id = docker.build(image,
                                                                "--no-cache --force-rm --build-arg branch=${env.BRANCH_NAME} --build-arg tag=${base_cpu_tag} -f ${dockerfile} .")
                                        // define additional docker_tag_cpu to mark it as "cpu" version
                                        docker_tag_cpu = (docker_tag == "latest") ? "cpu" : (docker_tag + "-cpu")
                                        image_cpu = docker_repository + "/" + image_name + ":" + docker_tag_cpu
                                        sh "docker tag ${image} ${image_cpu}"
                                        docker_ids.add(image_cpu)
                                    }

                                    // check that in the built image (cpu or default), DEEPaaS API starts as expected
                                    // EXCLUDE "cicd" branch
                                    // do it with only "cpu|default" image:
                                    // a) can stop before proceeding with "gpu" version b) "gpu" may fail without GPU hardware anyway
                                    if (env.BRANCH_NAME != 'cicd') {
                                        sh "rm -rf ai4os-hub-check-artifact"
                                        sh "git clone https://github.com/ai4os/ai4os-hub-check-artifact"
                                        sh "bash ai4os-hub-check-artifact/check-artifact ${image}"
                                        sh "rm -rf ai4os-hub-check-artifact"
                                    }

                                    docker_ids.add(image)

                                    // finally, build "-gpu" image, if configured
                                    if (build_gpu_tag) {
                                        // define additional docker_tag_gpu to mark "gpu" version
                                        docker_tag_gpu = (docker_tag == "latest") ? "gpu" : (docker_tag + "-gpu")
                                        image = docker_repository + "/" + image_name + ":" + docker_tag_gpu
                                        image_id = docker.build(image,
                                                                "--no-cache --force-rm --build-arg branch=${env.BRANCH_NAME} --build-arg tag=${base_gpu_tag} -f ${dockerfile} .")
                                        docker_ids.add(image)
                                    }

                                }
                            }
                        }

                        stage('Docker: delivery to registry') {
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
                }

                stage('Post-build tasks') {
                    parallel {

                        stage('Zenodo: integration stage') {
                            options {
                                timeout(time: 10, unit: 'MINUTES')
                            }
                            environment {
                                ZENODO_TOKEN = credentials('zenodo')
                            }

                            stages {
                                stage('Zenodo: enable Github integration') {
                                    steps {
                                        checkout scm
                                        script {
                                            withFolderProperties{
                                                zenodo_api_url = env.ZENODO_API_URL
                                                zenodo_community = env.ZENODO_COMMUNITY
                                            }
                                            github_api_url = env.REPO_URL.replace("github.com", "api.github.com/repos")
                                            // Get repository ID from GitHub API
                                            repoId = sh (returnStdout: true, script: "curl -s --max-time 10 ${github_api_url} | jq '.id'").trim()
                                            // Get webhook URL form GitHub API
                                            response = httpRequest authentication: 'github-ai4os-hub',
                                                       httpMode: 'GET',
                                                       timeout: 30,
                                                       url: "${github_api_url}/hooks"

                                            content = readJSON text: response.content

                                            for (entry in content) {
                                                if (entry.config.url.startsWith(zenodo_api_url)) {
                                                    println("Zenodo webhook already enabled")
                                                    // needZenodoRetrigger stays false; return early to skip enabling
                                                    needZenodoRetrigger = false
                                                    return
                                                }
                                            }

                                            needZenodoRetrigger = true
                                            // Otherwise, enable Zenodo integration
                                            httpRequest customHeaders: [[name: 'Authorization', value: 'Bearer ' + env.ZENODO_TOKEN]],
                                                        httpMode: 'POST',
                                                        timeout: 30,
                                                        url: "${zenodo_api_url}user/github/repositories/${repoId}/enable"
                                        }
                                    }
                                }

                                stage('Zenodo: trigger webhook on first integration') {
                                    when {
                                        expression {needZenodoRetrigger}
                                    }
                                    steps {
                                        checkout scm
                                        script {
                                            withFolderProperties{
                                                zenodo_api_url = env.ZENODO_API_URL
                                                zenodo_community = env.ZENODO_COMMUNITY
                                            }

                                            // Get webhook URL form GitHub API
                                            response = httpRequest authentication: 'github-ai4os-hub',
                                                       httpMode: 'GET',
                                                       timeout: 30,
                                                       url: "${github_api_url}/hooks"

                                            content = readJSON text: response.content

                                            for (entry in content) {
                                                if (entry.config.url.startsWith(zenodo_api_url)) {
                                                    println("Zenodo webhook enabled")
                                                    hookUrl = entry.config.url
                                                }
                                            }
                                            // Now, retrigger all releases to trigger Zenodo integration

                                            repository = sh (returnStdout: true, script: "curl -s --max-time 10 ${github_api_url}").trim()

                                            // Get all releases from GitHub API
                                            releases = httpRequest authentication: 'github-ai4os-hub',
                                                       httpMode: 'GET',
                                                       timeout: 30,
                                                       url: "${github_api_url}/releases"
                                            releases = readJSON text: releases.content

                                            // Uncomment this to retrigger all releases in reverse order,
                                            // and comment the next line
                                            // releases = releases.reverse()
                                            // Sync only the last release (if any releases exist)
                                            if (releases && releases.size() > 0) {
                                                releases = [releases[0]]
                                            } else {
                                                // No releases found; nothing to retrigger
                                                releases = []
                                            }

                                            for (release in releases) {
                                                println("Retriggering release: ${release.tag_name}")
                                                release = writeJSON returnText: true, json: release

                                                requestBody = '{"action": "published", "release": ' + release + ', "repository": ' + repository + '}'
                                                httpRequest httpMode: 'POST',
                                                            acceptType: 'APPLICATION_JSON', contentType: 'APPLICATION_JSON',
                                                            url: hookUrl,
                                                            quiet: true,
                                                            requestBody: requestBody,
                                                            validResponseCodes: "202,409"
                                            }
                                        }
                                    }
                                }

                                stage('Zenodo: get Zenodo DOI') {
                                    steps {
                                        checkout scm
                                        script {
                                            withFolderProperties{
                                                zenodo_api_url = env.ZENODO_API_URL
                                                zenodo_community = env.ZENODO_COMMUNITY
                                            }
                                            query = "type:software%20AND ${env.REPO_URL}"
                                            query = URLEncoder.encode(query, "UTF-8")

                                            // Search for Zenodo record in Zenodo API
                                            response = httpRequest customHeaders: [[name: 'Authorization', value: 'Bearer ' + env.ZENODO_TOKEN]],
                                                       httpMode: 'GET',
                                                       timeout: 30,
                                                       url: "${zenodo_api_url}/records?size=1&q=${query}"
                                            response = readJSON text: response.content

                                            def hits = response?.hits?.hits
                                            if (hits && hits.size() > 0 && hits[0]?.links?.parent_doi) {
                                                zenodoDoi = hits[0].links.parent_doi
                                                echo "Found Zenodo DOI: ${zenodoDoi}"
                                            } else {
                                                echo "No Zenodo record found for query '${query}'. Skipping DOI update."
                                            }
                                        }
                                    }
                                }

                                stage('Zenodo: update metadata files with Zenodo DOI') {
                                    when {
                                        expression {zenodoDoi}
                                        not {
                                            changeRequest()  //PR should not produce another PR
                                        }
                                    }
                                    environment {
                                        GITHUB_TOKEN = credentials('github-ai4os-hub')
                                    }
                                    steps {
                                        script {
                                            // Checkout the repository
                                            checkout scm

                                            // V2 metadata
                                            meta = readYaml file: env.METADATA_FILE

                                            if (meta["links"] == null) {
                                                meta["links"] = [:]
                                            }

                                            // Check if zenodoDoi needs to be updated
                                            // Update if: key not present, value is empty, or value differs from found zenodoDoi
                                            existing_zenodoDoi = meta["links"]["zenodo_doi"]
                                            needUpdate = false

                                            if (existing_zenodoDoi == null || existing_zenodoDoi == "" || existing_zenodoDoi != zenodoDoi) {
                                                needUpdate = true
                                            }

                                            if (needUpdate) {
                                                // Create a new branch, using shell, append a random suffix based on BUILD_NUMBER + GIT_COMMIT
                                                branchZenodoDoi = "zenodo-doi-${BUILD_NUMBER}-${env.GIT_COMMIT.take(7)}"
                                                sh "git checkout -b ${branchZenodoDoi}"

                                                // Setup git user
                                                sh "git config --global user.email 'ai4eosc-support@listas.csic.es'"
                                                sh "git config --global user.name 'AI4EOSC Jenkins user'"

                                                // Update zenodoDoi in metadata
                                                meta["links"]["zenodo_doi"] = zenodoDoi

                                                // If metadata already contains a DOI, do not
                                                // set it, as the user might have included it
                                                // on their own.
                                                if (!meta.containsKey("doi")) {
                                                    def zenodoParts = zenodoDoi.split("/")
                                                    meta["doi"] = zenodoParts[zenodoParts.length - 2] + "/" + zenodoParts[zenodoParts.length - 1]
                                                }

                                                writeYaml file: env.METADATA_FILE, data: meta, overwrite: true, prettyPrint: 4
                                                sh "git add ${env.METADATA_FILE}"

                                                sh "git diff --cached --quiet || git commit -m 'Add Zenodo DOI to metadata file(s)'"

                                                // Push the changes to the repository
                                                withCredentials([
                                                    gitUsernamePassword(credentialsId: 'github-ai4os-hub', gitToolName: 'git-tool')]) {
                                                        sh "git push origin ${branchZenodoDoi}"
                                                }

                                                // Get default branch for repo
                                                response = httpRequest authentication: 'github-ai4os-hub',
                                                           httpMode: 'GET',
                                                           timeout: 30,
                                                           url: "${github_api_url}"
                                                response = readJSON text: response.content
                                                defaultBranch = response["default_branch"]

                                                // Now, create a PR using GitHub API
                                                prBody = "This is an automated change.\\n\\nThis pull request includes the Zenodo DOI in the metadata file(s). The obtained Zenodo DOI is ${zenodoDoi}, please verify that this DOI corresponds to your repository, carefully review the changes and, if they are correct, merge the PR."
                                                prTitle = "Add Zenodo DOI to metadata"
                                                prHead = "${branchZenodoDoi}"
                                                pr = """{
                                                    "title": "${prTitle}",
                                                    "head": "${prHead}",
                                                    "base": "${defaultBranch}",
                                                    "body": "${prBody}"
                                                }"""

                                                // create a PR
                                                try {
                                                    response = httpRequest authentication: 'github-ai4os-hub',
                                                            httpMode: 'POST',
                                                            timeout: 30,
                                                            url: "${github_api_url}/pulls",
                                                            contentType: 'APPLICATION_JSON',
                                                            requestBody: pr

                                                    println("PR created: ${response.content}")
                                                } catch (err) {
                                                    unstable("PR request failed: ${err}")  //if PR fails, mark the stage and build as "unstable"
                                                }
                                            } else {
                                                echo "Zenodo DOI in metadata is already up-to-date (${existing_zenodoDoi} (existing) vs. ${zenodoDoi} (found)). Skipping branch/PR creation."
                                            }
                                        }
                                    }
                                }
                            }
                        }

                        stage("Catalog: trigger cache refresh") {
                            options {
                                timeout(time: 5, unit: 'MINUTES')
                            }
                            when {
                                anyOf {
                                    branch 'main'
                                    branch 'master'
                                    branch 'release/*'
                                    triggeredBy 'UserIdCause'
                                }
                            }
                            environment {
                                // AI4OS-PAPI-refresh-secret has to be set in Jenkins
                                AI4OS_PAPI_SECRET = credentials('AI4OS-PAPI-refresh-secret')
                            }
                            steps {
                                script {
                                    // build PAPI route to refresh the module
                                    withFolderProperties {
                                        // retrieve PAPI_URL and remove trailing slash "/" (AI4OS_PAPI_URL is set in Jenkins)
                                        AI4OS_PAPI_URL = stripTrailingSlash(env.AI4OS_PAPI_URL)
                                    }
                                    PAPI_REFRESH_URL = "${AI4OS_PAPI_URL}/v1/catalog/modules/refresh?item_name=${env.REPO_NAME}"
                                    // have to use "'" to avoid injection of credentials
                                    // see https://www.jenkins.io/doc/book/pipeline/jenkinsfile/#handling-credentials
                                    CURL_PAPI_CALL = "curl -si --max-time 30 -X PUT ${PAPI_REFRESH_URL} -H 'accept: application/json' " +
                                        '-H "Authorization: Bearer $AI4OS_PAPI_SECRET"'
                                    curlAndValidate(CURL_PAPI_CALL, PAPI_REFRESH_URL)
                                }
                            }
                        }

                        stage('OSCAR: update services') {
                            options {
                                timeout(time: 15, unit: 'MINUTES')
                            }
                            when {
                                not {
                                    changeRequest()  // don't trigger OSCAR update from PR
                                }                
                            }
                            agent {
                                docker {
                                    image 'ai4oshub/ci-images:python3.12'
                                }
                            }
                            environment {
                                OSCAR_SERVICE_TOKEN = credentials('oscar-service-token')
                            }

                            steps {
                                dir("_ai4os-hub-qa") {
                                    git branch: "master",
                                        url: 'https://github.com/ai4os/ai4os-hub-qa'
                                }
                                withFolderProperties {
                                    sh "./_ai4os-hub-qa/scripts/oscar_update.py"
                                }
                            }
                        }

                        stage("Provenance: update database") {
                            options {
                                timeout(time: 5, unit: 'MINUTES')
                            }
                            when {
                                anyOf {
                                    branch 'main'
                                    branch 'master'
                                    branch 'release/*'
                                    triggeredBy 'UserIdCause'
                                }
                            }
                            environment {
                                // Credentials have to be set in Jenkins
                                PROVENANCE_TOKEN = credentials('provenance-token')
                                MLFLOW = credentials('mlflow-readonly')
                            }
                            steps {
                                script {

                                    // build PROVENANCE route to refresh the module
                                    withFolderProperties {
                                        // retrieve PROVENANCE_URL and remove trailing slash "/"
                                        PROVENANCE_URL = stripTrailingSlash(env.AI4OS_PROVENANCE_URL)
                                    }
                                    PROVENANCE_REFRESH_URL = "${PROVENANCE_URL}/metadata"

                                    // We have to use "'" to avoid injection of credentials [1]
                                    // [1]: https://www.jenkins.io/doc/book/pipeline/jenkinsfile/#handling-credentials

                                    // In order for variable expansion to happen in bash, the string has
                                    // to be enclosed in double quotes. So to be able to expand MLFLOW_PSW
                                    // we have to wrap data with double quotes (--data "...").
                                    // But JSON also needs double quotes, so we have to escape them.
                                    // That's why the data section looks a bit funky with the \\\"
                                    CURL_PROVENANCE_CALL = "curl -i --max-time 30 " +
                                        "-X POST '${PROVENANCE_REFRESH_URL}' " +
                                        '-H "X-API-KEY: $PROVENANCE_TOKEN" ' +
                                        "-H 'Content-Type: application/json' " +
                                        "--data \"" +
                                        "{" +
                                        "    \\\"sources\\\": {" +
                                        "      \\\"applicationId\\\": \\\"${env.REPO_NAME}\\\"," +
                                        "      \\\"jenkinsWorkflow\\\": {" +
                                        "         \\\"name\\\": \\\"${env.REPO_NAME}\\\"," +
                                        "         \\\"group\\\": \\\"AI4OS-hub\\\"," +
                                        "         \\\"branch\\\": \\\"${env.BRANCH_NAME}\\\"," +
                                        "         \\\"build\\\": ${env.BUILD_NUMBER}" +
                                        "      }" +
                                        "    }," +
                                        "    \\\"credentials\\\": {" +
                                        "      \\\"mlflow\\\": {" +
                                        "         \\\"username\\\": \\\"${env.MLFLOW_USR}\\\"," +
                                        "         \\\"password\\\": \\\"" + '$MLFLOW_PSW' + "\\\"" +
                                        "      }" +
                                        "    }" +
                                        "}" +
                                        "\""

                                    curlAndValidate(CURL_PROVENANCE_CALL, PROVENANCE_REFRESH_URL)
                                }
                            }
                        }

                    } // end parallel
                } // end stage('Post-build tasks')
            } // end nested stages
        } // end stage('Module QA (hub modules only)')

    }
    post {
        // Clean after build
        always {
            cleanWs(cleanWhenNotBuilt: false,
                    deleteDirs: true,
                    disableDeferredWipeout: true,
                    notFailBuild: true,
                    patterns: [[pattern: '.gitignore', type: 'INCLUDE'],
                               [pattern: '.propsfile', type: 'EXCLUDE']])
        }
    }
}
