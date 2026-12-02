// vim: filetype=groovy

/** Return the given URL with any trailing slash removed. */
def stripTrailingSlash(String url) {
    return url.endsWith('/') ? url[0..-2] : url
}

/** Normalize a repository URL for comparison (no ".git", no trailing slash, lowercase). */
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

/** Return the matching test job path for the current multibranch job. */
def getTestJobPath(String jobName) {
    def jobPath = jobName.tokenize('/')
    if (jobPath.size() < 2) {
        error("Unexpected JOB_NAME format: ${jobName}")
    }
    return "/AI4OS-Hub-TEST/${jobPath.drop(1).join('/')}"
}

/**
 * Execute a pre-built curl command and validate the HTTP response status.
 * Errors the build if the status code is not 200 or 201.
 * NOTE: curlCmd must be constructed with single-quoted credential references
 * to prevent unsafe Groovy interpolation of secrets into the shell command.
 * curlCmd must not write the response to stdout (e.g. no "-i"/"-o"); the
 * status code is taken from curl's "-w %{http_code}" and the body is kept apart.
 */
def curlAndValidate(String curlCmd, String endpoint) {
    def bodyFile = ".curl_response_body"
    def statusCode = sh(returnStdout: true,
                        script: curlCmd + " -s -o ${bodyFile} -w '%{http_code}'").trim()
    def body = fileExists(bodyFile) ? readFile(bodyFile) : ""
    sh "rm -f ${bodyFile}"
    if (statusCode != "200" && statusCode != "201") {
        error("Returned status code = ${statusCode} when calling ${endpoint}: ${body}")
    }
}


// Docker images built in this run; global so post { always } can remove them.
// Kept as a plain script-scope binding: @Field is not usable in a CPS
// (declarative) pipeline script, and 'def' would not be visible across stages.
// NOSONAR
docker_ids = []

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
        MODULES = sh (returnStdout: true, script: "curl -sfSL --retry 3 --max-time 30 ${MODULES_CATALOG_URL}").trim()
        METADATA_FILE = "ai4-metadata.yml"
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

        // Let's run user tests for all repos
        stage("Tests: user-defined module tests") {
            when {
                anyOf {
                    expression {needBuild}
                    triggeredBy 'UserIdCause'
                }
            }
            steps {
                script {
                    build(job: getTestJobPath(env.JOB_NAME))
                }
            }
        }

        stage("Docker: build and delivery stage") {
            when {
                expression {isHubModule(env.MODULES, env.REPO_URL)}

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
                    steps {
                        script {
                            withFolderProperties{
                                docker_registry = env.AI4OS_REGISTRY
                                docker_repository = env.AI4OS_REGISTRY_REPOSITORY
                                // docker.withRegistry() expects a credentials ID, not the secret value
                                docker_registry_credentials = env.AI4OS_REGISTRY_CREDENTIALS ?: 'AIOS-registry-credentials'
                            }
                            docker_ids = []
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
                                docker.build(image,
                                             "--no-cache --force-rm --build-arg branch=${env.BRANCH_NAME} -f ${dockerfile} .")
                            }
                            // build "-cpu" image, if configured
                            if (build_cpu_tag) {
                                docker.build(image,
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
                                docker.build(image,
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
            when {
                expression {isHubModule(env.MODULES, env.REPO_URL)}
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
                            // Get repository ID from GitHub API (authenticated, to avoid anonymous rate limits)
                            response = httpRequest authentication: 'github-ai4os-hub',
                                       httpMode: 'GET',
                                       timeout: 30,
                                       url: "${github_api_url}"
                            repoId = readJSON(text: response.content).id
                            // Get webhook URL form GitHub API
                            response = httpRequest authentication: 'github-ai4os-hub',
                                       httpMode: 'GET',
                                       timeout: 30,
                                       url: "${github_api_url}/hooks"

                            content = readJSON text: response.content

                            // Normalize both sides so a trailing-slash mismatch does
                            // not cause the webhook to be re-enabled on every run
                            zenodo_api_url = stripTrailingSlash(zenodo_api_url)
                            for (entry in content) {
                                if (stripTrailingSlash(String.valueOf(entry.config.url)).startsWith(zenodo_api_url)) {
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

                            // Get webhook URL from GitHub API
                            zenodo_api_url = stripTrailingSlash(zenodo_api_url)
                            response = httpRequest authentication: 'github-ai4os-hub',
                                       httpMode: 'GET',
                                       timeout: 30,
                                       url: "${github_api_url}/hooks"

                            content = readJSON text: response.content

                            for (entry in content) {
                                if (stripTrailingSlash(String.valueOf(entry.config.url)).startsWith(zenodo_api_url)) {
                                    println("Zenodo webhook enabled")
                                    hookUrl = entry.config.url
                                }
                            }
                            // Now, retrigger all releases to trigger Zenodo integration

                            repository = httpRequest(authentication: 'github-ai4os-hub',
                                                     httpMode: 'GET',
                                                     timeout: 30,
                                                     url: "${github_api_url}").content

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
                            // Must be defined even if no record is found, as it is used in a "when" below
                            zenodoDoi = null
                            withFolderProperties{
                                zenodo_api_url = env.ZENODO_API_URL
                                zenodo_community = env.ZENODO_COMMUNITY
                            }
                            query = "type:software AND \"${env.REPO_URL}\""
                            query = URLEncoder.encode(query, "UTF-8")

                            // Search for Zenodo record in Zenodo API
                            response = httpRequest customHeaders: [[name: 'Authorization', value: 'Bearer ' + env.ZENODO_TOKEN]],
                                       httpMode: 'GET',
                                       timeout: 30,
                                       url: "${zenodo_api_url}/records?size=10&q=${query}"
                            response = readJSON text: response.content

                            // The full-text search can return unrelated records (forks, records
                            // only mentioning the URL), so only accept one linked to this repository
                            zenodoDoi = findZenodoParentDoi(response?.hits?.hits, env.REPO_URL)
                            if (zenodoDoi) {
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
                                // Use a fixed branch name so that subsequent builds update the same
                                // branch (and its open PR) instead of opening a new PR every time
                                branchZenodoDoi = "zenodo-doi"
                                sh "git checkout -B ${branchZenodoDoi}"

                                // Setup git user (repository-local, do not alter the agent's global config)
                                sh "git config user.email 'ai4eosc-support@listas.csic.es'"
                                sh "git config user.name 'AI4EOSC Jenkins user'"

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
                                        // The branch is owned by this pipeline, so it is safe to overwrite it
                                        sh "git push --force origin ${branchZenodoDoi}"
                                }

                                // If a PR for this branch is already open, the push above updated it
                                repoOwner = env.REPO_URL.tokenize('/')[-2]
                                response = httpRequest authentication: 'github-ai4os-hub',
                                           httpMode: 'GET',
                                           timeout: 30,
                                           url: "${github_api_url}/pulls?state=open&head=${repoOwner}:${branchZenodoDoi}"
                                openPrs = readJSON text: response.content
                                if (openPrs.size() > 0) {
                                    echo "Zenodo DOI PR already open (${openPrs[0].html_url}), updated its branch. Skipping PR creation."
                                    return
                                }

                                // Get default branch for repo
                                response = httpRequest authentication: 'github-ai4os-hub',
                                           httpMode: 'GET',
                                           timeout: 30,
                                           url: "${github_api_url}"
                                response = readJSON text: response.content
                                defaultBranch = response["default_branch"]

                                // Now, create a PR using GitHub API
                                prBody = "This is an automated change.\n\nThis pull request includes the Zenodo DOI in the metadata file(s). The obtained Zenodo DOI is ${zenodoDoi}, please verify that this DOI corresponds to your repository, carefully review the changes and, if they are correct, merge the PR."
                                // Let writeJSON do the escaping instead of building the JSON by hand
                                pr = writeJSON returnText: true, json: [
                                    title: "Add Zenodo DOI to metadata",
                                    head: branchZenodoDoi,
                                    base: defaultBranch,
                                    body: prBody.toString()
                                ]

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
                expression {isHubModule(env.MODULES, env.REPO_URL)}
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
                    CURL_PAPI_CALL = "curl --max-time 30 -X PUT ${PAPI_REFRESH_URL} -H 'accept: application/json' " +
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
                expression {isHubModule(env.MODULES, env.REPO_URL)}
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
                    git branch: 'master',
                        url: 'https://github.com/ai4os/ai4os-hub-qa'
                }
                withFolderProperties {
                    // Run the script through python3 explicitly; do not rely on
                    // the executable bit or shebang of an untracked checkout
                    sh "python3 ./_ai4os-hub-qa/scripts/oscar_update.py"
                }
            }
        }

        stage("Provenance: update database") {
            options {
                timeout(time: 5, unit: 'MINUTES')
            }
            when {
                expression {isHubModule(env.MODULES, env.REPO_URL)}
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

                    // Build the JSON payload with jq from environment variables, so that
                    // credentials are neither interpolated by Groovy [1] nor able to
                    // break the JSON/shell quoting (e.g. a '"' or '$' in the password).
                    // [1]: https://www.jenkins.io/doc/book/pipeline/jenkinsfile/#handling-credentials
                    def payloadFile = ".provenance_payload.json"
                    try {
                        sh '''
                            jq -n \
                                --arg app "$REPO_NAME" \
                                --arg branch "$BRANCH_NAME" \
                                --argjson build "$BUILD_NUMBER" \
                                --arg user "$MLFLOW_USR" \
                                --arg password "$MLFLOW_PSW" \
                                '{
                                    sources: {
                                        applicationId: $app,
                                        jenkinsWorkflow: {
                                            name: $app,
                                            group: "AI4OS-hub",
                                            branch: $branch,
                                            build: $build
                                        }
                                    },
                                    credentials: {
                                        mlflow: {username: $user, password: $password}
                                    }
                                }' > ''' + payloadFile

                        CURL_PROVENANCE_CALL = "curl --max-time 30 " +
                            "-X POST '${PROVENANCE_REFRESH_URL}' " +
                            '-H "X-API-KEY: $PROVENANCE_TOKEN" ' +
                            "-H 'Content-Type: application/json' " +
                            "--data @${payloadFile}"

                        curlAndValidate(CURL_PROVENANCE_CALL, PROVENANCE_REFRESH_URL)
                    } finally {
                        sh "rm -f ${payloadFile}"
                    }
                }
            }
        }

            } // end parallel
        } // end stage('Post-build tasks')

    }
    post {
        // Clean after build
        always {
            script {
                // Remove locally built images so they do not pile up on the agent
                docker_ids.each {
                    sh "docker rmi -f ${it} || true"
                }
            }
            cleanWs(cleanWhenNotBuilt: false,
                    deleteDirs: true,
                    disableDeferredWipeout: true,
                    notFailBuild: true)
        }
    }
}
