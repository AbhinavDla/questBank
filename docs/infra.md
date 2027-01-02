# Infrastructure

What runs where, and how to set it up once. **Nothing here has been created yet.** The AWS part is
Terraform, in `infra/terraform`. It's checked and tested in CI against a pretend AWS, and it has
never met the real one: read the first plan slowly.

| Piece | Service | Staging | Production |
| --- | --- | --- | --- |
| Web app and `/api` proxy | Cloudflare Pages | | |
| API container | ECS Express Mode | `questbank-api-staging` | `questbank-api-production` |
| Worker container | ECS on Fargate, one task, no address | `questbank-worker-staging` | `questbank-worker-production` |
| Images, tagged with the commit | ECR | `questbank-api` (shared) | `questbank-api` (shared) |
| Database | Neon Postgres | branch `staging` | branch `main` |
| Cache and limits | ElastiCache Serverless for Valkey, or none: the app works without | | |
| Photos | S3, private. `checks/` go after 31 days, `places/` stay | `questbank-photos-staging-<account>` | `questbank-photos-production-<account>` |
| Settings and secrets | SSM Parameter Store | `/questbank/staging/*` | `/questbank/production/*` |
| Logs | CloudWatch | | |

## The folders

```text
infra/terraform/
  shared/            images, GitHub's login, the budget. Never destroyed
  modules/service/   one environment: API, worker, roles, photos, logs, alarms
  envs/staging/      small, may be destroyed and built again
  envs/production/   two copies of the API, its own state
```

Terraform owns the shape: roles, sizes, networks, alarms. The deploy job owns the container: which
image, with which settings. `ignore_changes` in the module draws that line.

## Once per AWS account

By hand, because Terraform needs them before it can start:

- [ ] MFA on the root user, then an admin user in IAM Identity Center. Don't use root again.
- [ ] `aws configure sso`, and check with `aws sts get-caller-identity` that it's the right account.
- [ ] The bucket for Terraform's state. It can hold secrets, so: private, and with versions.

```bash
BUCKET=questbank-tfstate-<something unique>      # PowerShell: $BUCKET = "..."
aws s3api create-bucket --bucket $BUCKET --region us-east-1
aws s3api put-bucket-versioning --bucket $BUCKET --versioning-configuration Status=Enabled
aws s3api put-public-access-block --bucket $BUCKET --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
```

Then the shared part:

- [ ] `cd infra/terraform/shared`, `terraform init -backend-config="bucket=$BUCKET"`, `terraform apply`.
      It asks for your email, for the budget.
- [ ] Push one image by hand, because the services can't start without one. Later the deploy job does
      it: `docker build -t <ecr_repository_url>:first apps/api`, log in with
      `aws ecr get-login-password`, and push.

## Once per environment

- [ ] Secrets first (SecureString, see below): `DATABASE_URL` (Neon's `-pooler` address),
      `DIRECT_DATABASE_URL` (without the pooler, for migrations and the worker), `ANTHROPIC_API_KEY`.
      Mail, Google and reminders have keys of their own: [setup.md](setup.md).
- [ ] A time limit for every query of the API, set on its database role, because a pooler drops
      startup options: `ALTER ROLE questbank_api SET statement_timeout = '5s';`
- [ ] Create the tables: in `apps/api`, `alembic upgrade head` with the direct address.
- [ ] `cd infra/terraform/envs/staging`, `terraform init -backend-config="bucket=$BUCKET"`,
      `terraform plan`, read it, `terraform apply`. Say yes in the mail about the alarms.
- [ ] GitHub, Settings, Environments: copy the variables that `terraform output` prints, plus
      `AWS_DEPLOY_ROLE` and `ECR_REPOSITORY_URL` from `shared`. Production also gets you as required
      reviewer.
- [ ] Cloudflare Pages: root `apps/web`, build `npm run build`, output `dist`,
      `VITE_API_URL=/api`, and `API_ORIGIN` set to the address of the API.
- [ ] Last: the repository variables `DEPLOY` = `on`, and for plans on pull requests `TERRAFORM` =
      `on`, `TF_STATE_BUCKET` and `AWS_PLAN_ROLE`. Until then both do nothing.

The value of a secret is typed in, so it never lands in the shell's history:

```bash
# Mac (zsh)
read -rs "VALUE?Value: " && aws ssm put-parameter --type SecureString \
  --name /questbank/staging/DATABASE_URL --value "$VALUE" && unset VALUE
```

```powershell
# Windows (PowerShell 7)
$v = Read-Host "Value" -MaskInput
aws ssm put-parameter --type SecureString --name /questbank/staging/DATABASE_URL --value $v
Remove-Variable v
```

## Destroy staging, and build it again

The proof that the files are complete. And an idle staging costs about $30 to $40 a month, mostly for
the load balancer.

1. Right folder? Right account (`aws sts get-caller-identity`)? Anything in there that can't be made again?
2. `terraform plan -destroy`, and read every line. Then `terraform destroy`.
3. `terraform apply`, and write down how long it took: Mac `time terraform apply`, Windows
   `Measure-Command { terraform apply -auto-approve }`.
4. The API has a new address. Update `API_ORIGIN` in Cloudflare.

Images, secrets and the database aren't in there, so they survive.

In any plan, `-/+` means "delete and create again". On a bucket or a database: stop.
