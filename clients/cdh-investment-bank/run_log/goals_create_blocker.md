# Why Goals were not created automatically

## Short answer

I found the real GraphQL create API (`goalsMutations.createGoalsMetric`), but the **API key is forbidden** to create/update Goals. Read works; write returns `Forbidden access`.

## Evidence

| Step | Result |
|------|--------|
| REST `/goals*` | 404 |
| GraphQL `goals { metrics { … } }` | **OK** (reads demo goals) |
| GraphQL `goalsMutations.createGoalsMetric(...)` | Payload shape OK, but **`errors: Forbidden access`** |
| GraphQL `updateGoalsMetric` | Same **Forbidden** |

Known working create shape (once session auth allows it):

```graphql
mutation {
  goalsMutations {
    createGoalsMetric(
      title: "..."
      startOn: "2026-01-01"
      endOn: "2026-12-31"
      description: "..."
      assigneeId: 7016345
      parentId: "..."          # String id of parent metric
      targets: [
        { position: 1, targetValue: 25.0 }
        { position: 2, targetValue: 50.0 }
        { position: 3, targetValue: 75.0 }
        { position: 4, targetValue: 100.0 }
      ]
    ) {
      metric { id title }
      errors { ... on SimpleError { message type } }
    }
  }
}
```

Also exists: `createGoalsMetricGroup`, `updateGoalsMetric`, `deleteGoalsMetric`, `updateGoalsMetricGroup`.

## What unblocks create

Same pattern as avatar uploads: **browser/UI session** (cookie / access token), not only `x-api-key`.

Need from you:

```text
UC_UI_EMAIL=...
UC_UI_PASSWORD=...
```

Then we can run a Playwright/session script that logs in and calls `createGoalsMetric` for every row in `catalog.json` → `cascading_goals`.

## Until then

Create in UI with `cascade_goals_map.md`, **or** send UI login so the agent seeds Goals via session GraphQL.
