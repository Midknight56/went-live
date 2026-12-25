# Demo roles

The demo deploys a very small stack into two customer accounts. Each account needs one role that the builder user can use for a short time.

This file holds no account numbers. Replace the four placeholders when you make the roles:

| Placeholder | Meaning |
| --- | --- |
| `<MANAGEMENT_ACCOUNT_ID>` | The account that holds the builder user. |
| `<BUILDER_USER>` | The name of that IAM user. |
| `<CUSTOMER_A_ACCOUNT_ID>` | The first customer account. |
| `<CUSTOMER_B_ACCOUNT_ID>` | The second customer account. |

## Role in each customer account

Name: `WentLiveDemoDeployer`. Maximum session: 1 hour (the default). Make the same role in both customer accounts.

### Trust policy

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "BuilderMayUseThisRole",
      "Effect": "Allow",
      "Principal": { "AWS": "arn:aws:iam::<MANAGEMENT_ACCOUNT_ID>:user/<BUILDER_USER>" },
      "Action": "sts:AssumeRole"
    }
  ]
}
```

### Permissions policy

Name: `WentLiveDemoDeployerAccess`. It allows stack work on stacks named `wentlive-*` in us-east-2, and parameter work under `/wentlive/` and `/wentlive-demo/`. The old `wentlive-demo-*` stack names still fit the new pattern. Nothing else.

In the policy below, replace `<CUSTOMER_ACCOUNT_ID>` with the account the role lives in.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "DemoStacks",
      "Effect": "Allow",
      "Action": [
        "cloudformation:CreateStack",
        "cloudformation:UpdateStack",
        "cloudformation:DeleteStack",
        "cloudformation:DescribeStacks",
        "cloudformation:DescribeStackEvents",
        "cloudformation:DescribeStackResources"
      ],
      "Resource": "arn:aws:cloudformation:us-east-2:<CUSTOMER_ACCOUNT_ID>:stack/wentlive-*/*"
    },
    {
      "Sid": "DemoParameters",
      "Effect": "Allow",
      "Action": [
        "ssm:PutParameter",
        "ssm:GetParameter",
        "ssm:DeleteParameter"
      ],
      "Resource": [
        "arn:aws:ssm:us-east-2:<CUSTOMER_ACCOUNT_ID>:parameter/wentlive/*",
        "arn:aws:ssm:us-east-2:<CUSTOMER_ACCOUNT_ID>:parameter/wentlive-demo/*"
      ]
    }
  ]
}
```

If a stack step fails with an access error that names one more action on the parameter, add that one action to `DemoParameters` and write it in the decisions file with the error text. Do not widen the resource.

## One more statement for the builder user

Add this to the builder user's policy. It lets the user use the two roles and nothing else.

```json
{
  "Sid": "UseDemoRoles",
  "Effect": "Allow",
  "Action": "sts:AssumeRole",
  "Resource": [
    "arn:aws:iam::<CUSTOMER_A_ACCOUNT_ID>:role/WentLiveDemoDeployer",
    "arn:aws:iam::<CUSTOMER_B_ACCOUNT_ID>:role/WentLiveDemoDeployer"
  ]
}
```

## After you make them

1. Open each role in the console and compare its two policies with the text above, word for word.
2. Run the deploy script once for customer A: `demo\deploy.ps1 -Customer A -Version 1.0.0 -AccountA <CUSTOMER_A_ACCOUNT_ID> -AccountB <CUSTOMER_B_ACCOUNT_ID> -OpportunityId <an opportunity id>`.
3. The stack costs nothing: one standard parameter. Delete it when you are done: `demo\deploy.ps1 -Customer A -Teardown -AccountA ... -AccountB ...`.
4. Read the bill the day after.
