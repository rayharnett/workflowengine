# Simulation Trigger

## Overview

The Simulation Trigger is a special trigger type designed for testing and development workflows. It fires immediately when the workflow engine starts, making it ideal for:

- Testing workflow logic
- Development and debugging
- Demonstrations
- CI/CD pipeline testing

## Component Type

`trigger-simulation`

## Behavior

Unlike other triggers (like email polling), the simulation trigger:

1. **Fires immediately** when the workflow is loaded
2. **Fires only once** per engine startup
3. **Requires no external events** or polling
4. **Passes through initial data** to downstream nodes

## Usage

### In Workflow Definition

```json
{
  "id": "simulation-trigger-1",
  "type": "default",
  "position": { "x": 50, "y": 100 },
  "data": {
    "label": "Simulation Trigger",
    "componentType": "trigger-simulation",
    "properties": {
      "description": "Fires immediately for testing"
    }
  }
}
```

### Properties

The simulation trigger accepts the following optional properties:

- `description` (string): A description of what the trigger is testing

### Output

The simulation trigger produces the following output:

```json
{
  "triggered": true,
  "trigger_type": "simulation",
  "data": { /* input data passed to the trigger */ },
  "message": "Simulation trigger fired successfully"
}
```

## Example Workflow

See `examples/simple-llm-test.json` for a complete example of using the simulation trigger.

## Comparison with Other Triggers

| Feature | Simulation Trigger | Email Poll Trigger | Manual Trigger (Deprecated) |
|---------|-------------------|-------------------|---------------------------|
| Fires automatically | ✅ Yes (immediately) | ✅ Yes (on schedule) | ✅ Yes (immediately) |
| Requires external event | ❌ No | ✅ Yes (email) | ❌ No |
| Polling interval | N/A | Configurable | N/A |
| Use case | Testing/Development | Production email workflows | Testing (deprecated) |

## Migration from Manual Trigger

If you have workflows using the old `trigger-manual` component type, update them to use `trigger-simulation`:

**Before:**
```json
{
  "componentType": "trigger-manual"
}
```

**After:**
```json
{
  "componentType": "trigger-simulation"
}
```

The behavior is identical - both fire immediately when the workflow engine starts.

## Implementation Details

The simulation trigger is implemented in:

- **Executor**: `src/workflow_engine/node_executors/simulation_trigger_executor.py`
- **Trigger Manager**: `src/workflow_engine/trigger_manager.py` (SimulationTrigger class)

The trigger is registered when workflows are loaded and fires asynchronously via `asyncio.create_task()`.
