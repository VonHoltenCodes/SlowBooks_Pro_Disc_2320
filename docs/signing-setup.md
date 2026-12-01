# Signing setup

The disc's Windows launcher, `SlowBooksPro.exe`, is signed by the `sign` job in
[`.github/workflows/disc.yml`](../.github/workflows/disc.yml) with Azure Trusted Signing.
The job logs in to Azure with OpenID Connect: GitHub hands the job a short-lived token,
Azure checks who it is from, and no password or key is stored anywhere.

This is the one-time setup that has to be in place before that job can sign. It uses the
same signing account and certificate profile as the SlowBooks Pro product. Nothing in it
is secret, but the ids are left out of this page on purpose; read them from your own
Azure and GitHub accounts.

## 1. The `release` environment

The signing job runs in a GitHub environment named `release`. That name becomes part of
the token's subject, so it must match exactly.

```sh
gh api -X PUT repos/OWNER/REPO/environments/release
```

Or: the repository's Settings, Environments, New environment, `release`. Adding required
reviewers to the environment is fine. A branch or tag rule must allow both the branch
you run the workflow from by hand (`main`) and tags named `pressing-*`, or the `sign`
job is refused.

## 2. Three repository secrets

| Secret | Holds |
|---|---|
| `AZURE_CLIENT_ID` | The application (client) id of the signing app in Microsoft Entra |
| `AZURE_TENANT_ID` | The directory (tenant) id |
| `AZURE_SUBSCRIPTION_ID` | The subscription that holds the signing account |

```sh
gh secret set AZURE_CLIENT_ID --repo OWNER/REPO
gh secret set AZURE_TENANT_ID --repo OWNER/REPO
gh secret set AZURE_SUBSCRIPTION_ID --repo OWNER/REPO
```

Each command asks for the value. These are identifiers rather than passwords, but keeping
them as secrets keeps them out of the logs.

## 3. A federated credential for this repository

The signing app has to trust tokens from this repository's `release` environment. In the
Azure portal: Microsoft Entra ID, App registrations, the signing app, Certificates &
secrets, Federated credentials, Add credential, "GitHub Actions deploying Azure
resources". Or from the command line:

```sh
az ad app federated-credential create --id APP_CLIENT_ID --parameters '{
  "name": "github-disc-release",
  "issuer": "https://token.actions.githubusercontent.com",
  "subject": "repo:OWNER/REPO:environment:release",
  "audiences": ["api://AzureADTokenExchange"]
}'
```

### Newer repositories put ids in the subject

GitHub now gives a newly created repository a token subject with the owner's and the
repository's numeric ids in it:

```
repo:OWNER@OWNER_ID/REPO@REPO_ID:environment:release
```

Older repositories still use the plain form, `repo:OWNER/REPO:environment:release`. Azure
matches the subject exactly, so if the login step fails with `AADSTS700213` (no matching
federated identity record), add a second credential with the id form. Having both does
no harm.

Read the two ids with `gh`:

```sh
gh api users/OWNER --jq .id        # OWNER_ID
gh api repos/OWNER/REPO --jq .id   # REPO_ID
```

(For an organization, `gh api orgs/OWNER --jq .id` gives the same number.)

## 4. Permission to sign

The signing app's service principal needs the **Artifact Signing Certificate Profile
Signer** role on the signing account (or on the certificate profile). If the product's
signing already works with the same app, this is already done; adding a federated
credential does not change the app's roles.

## Checking it

Run the workflow by hand (Actions, Disc, Run workflow) with **Publish** left off. The
`sign` job ends by checking that Windows reports the signature as valid and timestamped;
if it does, the setup is complete.
