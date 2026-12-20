from typing_extensions import Buffer
import bpy
import collections.abc
from bpy.types import (
    Modifier,
    NodesModifier,
    Scene,
    Context,
    GreasePencilFrame,
    GreasePencilLayer,
    GreasePencilv3Layers,
    IDMaterials,
    Collection,
    Depsgraph,
    Material,
    Object,
    GreasePencil,
    GeometrySet,
    WindowManager,
)
from .blend_loader import load_grease_pencil_to_mesh_node_tree


def get_evaluated_geometry(
    obj: Object, frame: int, layer: int, context: Context
) -> tuple[GeometrySet, Object]:
    temp_mesh_data_block = bpy.data.meshes.new("TEMP_MESH")
    temp_obj = bpy.data.objects.new("TEMP", temp_mesh_data_block)
    bpy.context.collection.objects.link(temp_obj)
    with bpy.context.temp_override(
        selected_objects=[temp_obj], object=temp_obj, active_object=temp_obj
    ):
        bpy.ops.object.mode_set(mode="OBJECT")
        geo_node_modifier: None | Modifier = temp_obj.modifiers.new("GeoNodes", "NODES")
        assert isinstance(geo_node_modifier, NodesModifier)
        ng = load_grease_pencil_to_mesh_node_tree()
        assert ng is not None
        geo_node_modifier.node_group = ng
        assert geo_node_modifier.properties is not None
        # Object input
        geo_node_modifier.properties.inputs.Socket_8.value = obj  # type: ignore
        # Layer Index Input
        geo_node_modifier.properties.inputs.Socket_12.value = layer  # type: ignore
        # Fill Mode Input
        geo_node_modifier.properties.inputs.Socket_9.value = "Triangles"  # type: ignore
        # Fill Rule Input
        geo_node_modifier.properties.inputs.Socket_10.value = "Even-Odd"  # type: ignore
        # Resample Curves Input
        geo_node_modifier.properties.inputs.Socket_6.value = True  # type: ignore
        # Resample Method
        geo_node_modifier.properties.inputs.Socket_4.value = "Evaluated"  # type: ignore
        # Resample Count
        geo_node_modifier.properties.inputs.Socket_7.value = 30  # type: ignore
        # Resample Length
        geo_node_modifier.properties.inputs.Socket_3.value = 0.01  # type: ignore

        depsgraph: bpy.types.Depsgraph = bpy.context.evaluated_depsgraph_get()
        object_eval = depsgraph.id_eval_get(temp_obj)
        data = object_eval.evaluated_geometry()
        return data, temp_obj


class GreasyGreasePencilDrawing:
    def __init__(self) -> None:
        self.fills = []
        self.strokes = []


class GreasyGreasePencilFrame:
    def __init__(self, index: int) -> None:
        self.frame_index = index
        self.drawings: list[GreasyGreasePencilDrawing] = []
        self.vertices: list[float] = []
        self.attributes: list[float] = []

    def add_layer(
        self,
        obj: Object,
        layer_index: int,
        layer: GreasePencilLayer,
        frame: GreasePencilFrame,
        context: Context,
    ):
        assert obj is not None
        temp_obj = None
        try:
            geo, temp_obj = get_evaluated_geometry(
                obj, frame.frame_number, layer_index, context
            )
            print("GOT GEO")
            # drawing = frame.drawing
            return
        finally:
            if temp_obj != None:
                bpy.data.objects.remove(temp_obj)


class GreasyGreasePencilLayerDefinition:
    def __init__(self, name: str, layer: GreasePencilLayer) -> None:
        self.name = name
        self.blend_mode = layer.blend_mode
        self.opacity = layer.opacity
        self.translation = [
            layer.translation.x,
            layer.translation.y,
            layer.translation.z,
        ]
        self.rotation = [layer.rotation.x, layer.rotation.y, layer.rotation.z]
        self.scale = [layer.scale.x, layer.scale.y, layer.scale.z]
        self.tint_color = [layer.tint_color.r, layer.tint_color.g, layer.tint_color.b]
        self.tint_factor = layer.tint_factor
        self.radius_offset = layer.radius_offset
        self.use_lights = layer.use_lights
        self.use_masks = layer.use_masks
        self.mask_layers = []
        if self.use_masks:
            for mask_layer in layer.mask_layers:
                if mask_layer.hide:
                    continue
                self.mask_layers.append([mask_layer.name, mask_layer.invert])


class GreasyGreasePencilObjectDefinition:
    def __init__(
        self,
        name: str,
        materials: IDMaterials,
        layers: GreasePencilv3Layers,
        context: Context,
        obj: Object,
    ) -> None:
        self.name = name
        self.layers = []
        self.materials = []
        for material in materials:
            if material is not None:
                self.materials.append(material.name)
            else:
                self.materials.append(None)
        for layer in layers:
            self.layers.append(GreasyGreasePencilLayerDefinition(layer.name, layer))
        frames: dict[int, GreasyGreasePencilFrame] = {}

        def get_frame_key(item: GreasyGreasePencilFrame):
            return item.frame_index

        self.frames = sorted(
            self.add_frames(obj, layers, context).values(), key=get_frame_key
        )

    def add_frames(
        self, obj: Object, layers: GreasePencilv3Layers, context: Context
    ) -> dict[int, GreasyGreasePencilFrame]:
        result: dict[int, GreasyGreasePencilFrame] = {}
        for layer_index, layer in enumerate(layers):
            frames = layer.frames
            if frames == None:
                continue
            for frame in layer.frames:
                current_greasy_frame = None
                if frame.frame_number not in result:
                    current_greasy_frame = GreasyGreasePencilFrame(frame.frame_number)
                    result[frame.frame_number] = current_greasy_frame
                    context.scene.frame_set(frame.frame_number)
                else:
                    current_greasy_frame = result[frame.frame_number]
                current_greasy_frame.add_layer(obj, layer_index, layer, frame, context)
        return result


class GreasyGreasePencilMaterialDefinition:
    def __init__(self, material: Material) -> None:
        self.name = material.name
        assert material.grease_pencil is not None
        grease_pencil_material = material.grease_pencil
        self.fill_style = 0
        if grease_pencil_material.fill_style == "GRADIENT":
            self.fill_style = 1
        elif grease_pencil_material.fill_style == "TEXTURE":
            self.fill_style = 2
            self.fill_texture = grease_pencil_material.fill_image


class GreasyFileFormat:
    def __init__(
        self,
        collection: Collection,
        frame_range: collections.abc.Sequence[int],
        context: Context,
    ):
        self.collection = collection
        self.grease_pencil_objects: list[GreasyGreasePencilObjectDefinition] = []
        self.grease_pencil_materials: dict[
            str, GreasyGreasePencilMaterialDefinition
        ] = {}
        for obj in self.collection.all_objects:
            assert obj is not None
            if obj.type != "GREASEPENCIL":
                continue
            assert isinstance(obj.data, GreasePencil)
            grease_pencil_data: GreasePencil = obj.data
            greasy_object = GreasyGreasePencilObjectDefinition(
                obj.name,
                grease_pencil_data.materials,
                grease_pencil_data.layers,
                context,
                obj,
            )
            self.grease_pencil_objects.append(greasy_object)
            for material_slot in obj.material_slots:
                if material_slot.material is None:
                    continue
                mat = material_slot.material
                if mat.name not in self.grease_pencil_materials:
                    self.grease_pencil_materials[mat.name] = (
                        GreasyGreasePencilMaterialDefinition(mat)
                    )

    def encode_data(self) -> Buffer:
        buffer = bytes([])
        return buffer
