# Infrastructure

What runs where, and how to set it up once. Nothing here has been created yet: tick a box when
you do it, and write down the name you used. On Day 41 the AWS part becomes Terraform.

| Piece | Service | Staging | Production |
| --- | --- | --- | --- |
| Web app and `/api` proxy | Cloudflare Pages | | |
| API container | ECS Express Mode | `questbank-api-staging` | `questbank-api-production` |
| Worker container | ECS on Fargate, one task, no address | `questbank-worker-staging` | `questbank-worker-production` |
| Images, tagged with the commit | ECR | `questbank-api` (shared) | `questbank-api` (shared) |
| Database | Neon Postgres | branch `staging` | branch `main` |
| Cache and limits | ElastiCache Serverless for Valkey, or none: the app works without | | |
| Photos | S3, private, deleted after 30 days | `questbank-photos-staging` | `questbank-photos-production` |
| Settings and secrets | SSM Parameter Store | `/questbank/staging/*` | `/questbank/production/*` |
| Logs | CloudWatch | | |

## Once per AWS account

- [ ] MFA on the root user, then an admin user in IAM Identity Center. Don't use root again.
- [ ] A budget alert at $10, and Cost Anomaly Detection.
- [ ] Tags on everything: `project=questbank`, `env=staging` or `env=production`.
- [ ] The GitHub OIDC provider, and a deploy role that trusts only
      `repo:AbhinavDla/questbank:environment:staging` and `...:environment:production`.
- [ ] The role may: push to the ECR repository, read `/questbank/*` parameters, use the ECS Express
      Mode actions, and pass the two ECS roles (`iam:PassRole`). If a deploy says "not
      authorized", add the action it names, not `*`.
- [ ] Execution role: `AmazonECSTaskExecutionRolePolicy`, plus `ssm:GetParameters` on
      `/questbank/*`.
- [ ] Task role, for our own code: `s3:GetObject`, `s3:PutObject` and `s3:DeleteObject` on the photo
      bucket of its environment, and nothing else.
- [ ] Infrastructure role: `AmazonECSInfrastructureRoleforExpressGatewayServices`.

## Once per environment

- [ ] Parameters (SecureString): `DATABASE_URL` (Neon's `-pooler` address), `DIRECT_DATABASE_URL`
      (without the pooler, for migrations), `JWT_SECRET`, `ANTHROPIC_API_KEY`.
- [ ] A time limit for every query of the API, set on its database role, because a pooler drops
      startup options: `ALTER ROLE questbank_api SET statement_timeout = '5s';`
- [ ] The worker's task definition and service `questbank-worker-<env>`: the same image and secrets,
      plus `DIRECT_DATABASE_URL`, one container named `worker`, and the command
      `python -m questbank.worker`.
- [ ] GitHub, Settings, Environments: variables `AWS_DEPLOY_ROLE`, `ECR_REPOSITORY_URL`,
      `ECS_EXECUTION_ROLE`, `ECS_INFRASTRUCTURE_ROLE`, `ECS_TASK_ROLE`, `PHOTO_BUCKET` and `WEB_ORIGIN` (the web address, no slash
      at the end). Production also gets you as required reviewer.
- [ ] Cloudflare Pages: root `apps/web`, build `npm run build`, output `dist`,
      `VITE_API_URL=/api`, and `API_ORIGIN` set to the address of the API.
- [ ] Last: the repository variable `DEPLOY` = `on`. Until then the deploy workflow does nothing.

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
