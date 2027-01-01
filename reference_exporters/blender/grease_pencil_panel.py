import collections.abc
import bpy.path
from bpy.types import Context
from bpy_extras.io_utils import ExportHelper
from rna_prop_ui import PropertyPanel
from .greasy_file_format import GreasyFile
from typing_extensions import Buffer
import gzip
import os


class GreasePencilExporterOperator(bpy.types.Operator):
    bl_idname = "greasyexporter.export_operator"
    bl_label = "Export"

    @classmethod
    def poll(cls, context):
        return context.collection != context.scene.collection

    def execute(self, context: Context):
        """Execute the operator

        :param context: (never None)
        :return: result
        """
        assert context.collection is not None
        collection = context.collection
        output_path: str = collection.grease_pencil_export_filepath
        frame_range: collections.abc.Sequence[int] = (
            collection.grease_pencil_export_frame_range
        )
        file_format = GreasyFile(collection, (frame_range[0], frame_range[1]), context)
        data = file_format.encode_data()
        output_path = bpy.path.abspath(f"{output_path}")
        if os.path.exists(output_path):
            os.remove(output_path)
        with gzip.open(output_path, mode="wb") as f:
            f.write(data)
        return {"FINISHED"}


class GreasePencilFillPanel(bpy.types.Panel):
    bl_idname = "greasyexporter.COLLECTION_PT_grease_pencil_exporter_fill"
    bl_label = "Fill Settings"
    bl_parent_id = "greasyexporter.COLLECTION_PT_grease_pencil_exporter_panel"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "collection"
    bl_options = set(["DEFAULT_CLOSED"])

    @classmethod
    def poll(cls, context: Context):
        return context.collection != context.scene.collection

    def draw(self, context: Context):
        collection = context.collection
        assert self.layout is not None
        row = self.layout.row()
        row.prop(collection, "grease_pencil_export_fill_method", text="Method")
        row = self.layout.row()
        row.prop(collection, "grease_pencil_export_fill_rule", text="Rule")


class GreasePencilExporterResamplePanel(bpy.types.Panel):
    bl_idname = "greasyexporter.COLLECTION_PT_grease_pencil_exporter_resample"
    bl_label = "Resample Curves"
    bl_parent_id = "greasyexporter.COLLECTION_PT_grease_pencil_exporter_panel"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "collection"
    bl_options = set(["DEFAULT_CLOSED"])

    @classmethod
    def poll(cls, context: Context):
        return context.collection != context.scene.collection

    def draw_header(self, context):
        collection = context.collection
        assert self.layout is not None
        self.layout.prop(collection, "grease_pencil_export_resample_curves", text="")

    def draw(self, context: Context):
        collection = context.collection
        assert self.layout is not None
        row = self.layout.row()
        row.prop(collection, "grease_pencil_export_resample_mode")
        row.enabled = collection.grease_pencil_export_resample_curves
        row = self.layout.row()
        row.enabled = collection.grease_pencil_export_resample_curves
        if collection.grease_pencil_export_resample_mode == "Count":  # count
            row.prop(collection, "grease_pencil_export_resample_count")
        elif collection.grease_pencil_export_resample_mode == "Length":  # length
            row.prop(collection, "grease_pencil_export_resample_length")


class GreasePencilExporterPanel(bpy.types.Panel):
    bl_idname = "greasyexporter.COLLECTION_PT_grease_pencil_exporter_panel"
    bl_label = "Greasy Exporter"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "collection"

    @classmethod
    def poll(cls, context):
        return context.collection != context.scene.collection

    def draw(self, context):
        assert self.layout is not None
        collection: bpy.types.Collection | None = context.collection
        assert collection is not None
        self.layout.prop(collection, "grease_pencil_export_filepath")
        split = self.layout.split(factor=0.3, align=True)
        split.label(text="Frame Range")
        column = split.column()
        column.prop(collection, "grease_pencil_export_frame_range", text="")
        row = self.layout.row()
        row.enabled = collection.grease_pencil_export_filepath != ""  # type: ignore
        row.operator(GreasePencilExporterOperator.bl_idname, icon="EXPORT")


def register():
    bpy.types.Collection.grease_pencil_export_filepath = bpy.props.StringProperty(  # type: ignore
        name="File Path",
        description="Path to Greasy file",
        default="Untitled.greasy.gz",
        subtype="FILE_PATH",
        options={"OUTPUT_PATH"},
    )

    bpy.types.Collection.grease_pencil_export_resample_curves = bpy.props.BoolProperty(  # type: ignore
        name="Resample Curves",
        description="Resample curves to reduce point count",
        default=False,
    )

    bpy.types.Collection.grease_pencil_export_fill_method = bpy.props.EnumProperty(  # type: ignore
        name="Fill Method",
        description="How to fill grease pencil curves",
        items=(
            (
                "Triangles",
                "Triangles",
                "Fills are triangulated",
                "",
                0,
            ),
            (
                "Ngons",
                "N-gons",
                "Fills allow n-gons",
                "",
                1,
            ),
        ),
        default="Triangles",
    )

    bpy.types.Collection.grease_pencil_export_fill_rule = bpy.props.EnumProperty(  # type: ignore
        name="Fill Rule",
        description="Rule used to determine which regions are inside or outside",
        items=(
            (
                "Even-Odd",
                "Even-Odd",
                "Alternate inside/outside based on crossing count",
                "",
                0,
            ),
            (
                "Non-Zero",
                "Non-Zero",
                "Overlapping Curves with the same winding direction are filled as a union",
                "",
                1,
            ),
        ),
        default="Even-Odd",
    )

    bpy.types.Collection.grease_pencil_export_resample_mode = bpy.props.EnumProperty(  # type: ignore
        name="Mode",
        description="How to specify the amount of samples\nValue",
        items=(
            (
                "Evaluated",
                "Evaluated",
                "Output the spline's evaluated points, based on the resolution attribute for NURBS and Bézier splines. Poly splines are unchanged",
                "",
                0,
            ),
            ("Count", "Count", "Sample the specified points along each spline", "", 1),
            (
                "Length",
                "Length",
                "Calculate the number of samples by splitting each spline into segments with the specified length",
                "",
                2,
            ),
        ),
        default="Evaluated",
    )

    bpy.types.Collection.grease_pencil_export_resample_count = bpy.props.IntProperty(  # type: ignore
        name="Count", default=1, min=0, subtype="UNSIGNED"
    )

    bpy.types.Collection.grease_pencil_export_resample_length = bpy.props.FloatProperty(  # type: ignore
        name="Length", default=1, min=0, subtype="DISTANCE"
    )

    def set_frame_range_transform(
        item, new: collections.abc.Sequence, old: collections.abc.Sequence, _
    ) -> collections.abc.Sequence[int]:
        if old[0] != new[0]:
            if new[0] > new[1]:
                return [new[1], new[1]]
        elif old[1] != new[1]:
            if new[1] < new[0]:
                return [new[0], new[0]]

        return new

    bpy.types.Collection.grease_pencil_export_frame_range = bpy.props.IntVectorProperty(  # type: ignore
        name="Frame Range",
        description="Range to export",
        default=[1, 1],
        size=2,
        soft_min=0,
        set_transform=set_frame_range_transform,
    )
    pass


def unregister():
    pass
