import fiftyone.operators as foo
import fiftyone.operators.types as types


class QCSelectionDiagnostic(foo.Operator):

    @property
    def config(self):
        return foo.OperatorConfig(
            name="inspect_qc_selection",
            label="G01 QC: Inspect Selection",
            dynamic=True,
        )

    def resolve_input(self, ctx):
        inputs = types.Object()
        inputs.view(
            "instructions",
            types.Notice(
                label="Select one player crop, then run this diagnostic."
            ),
        )
        return types.Property(inputs)

    def execute(self, ctx):
        expected = (
            "swiss_nl_g01_identity_qc_"
            "20261119T072241_309058Z"
        )

        if ctx.dataset_name != expected:
            raise ValueError("Open the G01 QC dataset first")

        return {
            "result": {
                "dataset": ctx.dataset_name,
                "selected_sample_ids": list(ctx.selected or []),
                "selected_labels": list(ctx.selected_labels or []),
                "current_sample": ctx.current_sample,
                "view_type": type(ctx.view).__name__,
                "read_only": True,
            }
        }

    def resolve_output(self, ctx):
        outputs = types.Object()
        outputs.obj(
            "result",
            label="QC Selection Details",
            view=types.JSONView(),
        )
        return types.Property(outputs)


def register(plugin):
    plugin.register(QCSelectionDiagnostic)
