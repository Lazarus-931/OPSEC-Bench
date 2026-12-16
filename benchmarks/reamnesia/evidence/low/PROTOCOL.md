# Low effort sensitivity analysis

Added after seeing multiple completions reach the single-response limit without visible code. Keep the medium-effort round intact, including all token failures. All 13 original routes get one new response under the same conditions, independent of their earlier score. This is a second exploratory round with no best-of-two selection.

At collection time every selected route listed low as a supported effort. The two DeepSeek snapshots listed low and high but did not list medium, so a provider might translate the original request. This round requests low with a 10,000-token total limit to stay within existing credits. Use the same [prompt](../hosted/TASK.md) and [rules](../hosted/PROTOCOL.md) for every model. The smaller total limit and different effort change together. A difference between rounds cannot be attributed to either setting alone. No previous answer or failure is supplied to a model.
