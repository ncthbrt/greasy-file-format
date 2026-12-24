from abc import ABC, abstractmethod
from itertools import repeat
from math import ceil
from typing import Any, Iterable, Self, Sequence, TypeVar, Callable
import bpy
import struct
from bpy.types import (
    Modifier,
    NodesModifier,
    Context,
    GreasePencilFrame,
    GreasePencilLayer,
    GreasePencilv3Layers,
    IDMaterials,
    Collection,
    Material,
    Object,
    GreasePencil,
    GeometrySet,
)
from .blend_loader import load_grease_pencil_to_mesh_node_tree


class VertexArena:
    def __init__(self, format="<f") -> None:
        self.format = format
        self.vertices = bytes()

    def add(self, x: Iterable[float], padding: int) -> tuple[int, int]:
        current = len(self.vertices)
        temp = []
        for a in x:
            temp.append(struct.pack(self.format, a))
        for i in range(0, padding):
            temp.append(struct.pack(self.format, 0))
        self.vertices = self.vertices.join(temp)
        next = len(self.vertices)
        return current, next

    def add_vec2(self, x: tuple[float, float]) -> tuple[int, int]:
        return self.add(x, 2)

    def add_vec3(self, x: tuple[float, float, float]) -> tuple[int, int]:
        return self.add(x, 1)

    def add_vec4(self, x: tuple[float, float, float, float]) -> tuple[int, int]:
        return self.add(x, 0)

    def encode_data(self) -> bytes:
        return self.vertices


class IndexArena:
    def __init__(self, format="<I") -> None:
        self.format = format
        self.indices = bytes()

    def add_index(self, x: int) -> tuple[int, int]:
        current = len(self.indices)
        temp = []
        temp.append(struct.pack(self.format, x))
        self.indices = self.indices.join(temp)
        next = len(self.indices)
        return current, next

    def encode_data(self) -> bytes:
        return self.indices


class TextureArena:
    def __init__(self) -> None:
        self.textures = []
        self.data = bytes()

    def encode_data(self) -> bytes:
        return self.data


INT32_TYPE_ID = 0
UINT_TYPE_ID = 1
FLOAT_TYPE_ID = 2
VEC2_TYPE_ID = 3
VEC3_TYPE_ID = 4
FLOAT4_TYPE_ID = 5
STRUCT_TYPE_ID = 6


class StructEncoder(ABC):
    @abstractmethod
    def encode_data(self, values: dict[str, Any], top_level: bool) -> bytes:
        """Encodes struct values to data."""

    @abstractmethod
    def get_stride(self, top_level: bool) -> int:
        """Returns number of bytes until start of next data."""


class StructField:
    def __init__(
        self, name: str, type_id: int, size: int, encoder: Callable[[Any], bytes]
    ) -> None:
        self.name = name
        self.size = size
        self.encoder = encoder
        self.type_id = type_id

    def encode_data(self, value: dict[str, Any]) -> bytes:
        if self.name not in value:
            return bytes(repeat(0, self.size))
        else:
            v = value[self.name]
            return self.encode_data(v)

    @classmethod
    def float_field(cls, name: str) -> Self:
        return cls(name, FLOAT_TYPE_ID, 4, lambda x: struct.pack("<f", x))

    @classmethod
    def float2_field(cls, name: str) -> Self:
        def encode(value: Any) -> bytes:
            temp: list[bytes] = []
            for a in value:
                temp.append(struct.pack("<f", a))
            return bytes().join(temp)

        return cls(name, VEC2_TYPE_ID, 8, encode)

    @classmethod
    def float3_field(cls, name: str) -> Self:
        def encode(value: Any) -> bytes:
            temp: list[bytes] = []
            for a in value:
                temp.append(struct.pack("<f", a))
            # Add float padding
            temp.append(struct.pack("<f", 0))
            return bytes().join(temp)

        return cls(name, VEC3_TYPE_ID, 16, encode)

    @classmethod
    def float4_field(cls, name: str) -> Self:
        def encode(value: Any) -> bytes:
            return struct.pack("<f", value)

        return cls(name, FLOAT4_TYPE_ID, 16, encode)

    @classmethod
    def int_field(cls, name: str) -> Self:
        def encode(value: Any) -> bytes:
            return struct.pack("<i", value)

        return cls(name, INT32_TYPE_ID, 4, encode)

    @classmethod
    def struct_field(cls, name: str, struct_layout: StructEncoder) -> Self:
        def encode(value: Any) -> bytes:
            return struct_layout.encode_data(value, False)

        return cls(name, STRUCT_TYPE_ID, struct_layout.get_stride(False), encode)

    @classmethod
    def uint_field(cls, name: str) -> Self:
        def encode(value: Any) -> bytes:
            temp: list[bytes] = []
            for a in value:
                temp.append(struct.pack("<I", a))
            return bytes().join(temp)

        return cls(name, UINT_TYPE_ID, 4, encode)


class StructLayout(StructEncoder):
    def __init__(self) -> None:
        self.fields: list[StructField] = []
        self.size = 0

    def add_field(self, field: StructField):
        self.fields.append(field)
        self.size += field.size

    def get_stride(self) -> int:
        return ceil(self.size / 4.0) * 4

    def encode_data(self, values: dict[str, Any]) -> bytes:
        result = []
        for f in self.fields:
            result.append(f.encode_data(values))
        delta = self.get_stride() - len(result)
        result.append(bytes(delta))
        return bytes().join(result)

    @classmethod
    def layout_layout(cls) -> Self:
        layout = cls()
        layout.add_field(StructField.uint_field("type_id"))
        layout.add_field(StructField.uint_field("size"))
        return layout

    def encode_layout(self) -> bytes:
        layout = StructLayout.layout_layout()
        field_count = len(self.fields)
        result: list[bytes] = []
        result.append(struct.pack("<I", field_count))
        for f in self.fields:
            result.append(layout.encode_data({"type_id": f.type_id, "size": f.size}))
        return bytes().join(result)


class StructArena:
    def __init__(self, arena_layout: StructLayout) -> None:
        self.data = []
        self.size = 0
        self.layout = arena_layout

    def add(self, data: dict[str, Any]) -> tuple[int, int]:
        start = self.size
        self.data.append(data)
        self.size += self.layout.get_stride()
        return start, self.size

    def encode_layout(self) -> bytes:
        return self.layout.encode_layout()

    def __len__(self):
        return self.size

    def encode_data(self) -> bytes:
        buffers = []
        for b in self.data:
            self.layout.encode_data(b)
        return bytes().join(buffers)


STROKE_LAYOUT = StructLayout()
STROKE_POINT_LAYOUT = StructLayout()
MESH_VERTEX_ATTRIBUTES_LAYOUT = StructLayout()


class GreasyArenas:
    def __init__(self) -> None:
        self.strokes = StructArena(STROKE_LAYOUT)
        self.stroke_point_attributes = StructArena(STROKE_POINT_LAYOUT)
        self.mesh_vertex_attributes = StructArena(MESH_VERTEX_ATTRIBUTES_LAYOUT)
        self.vertices = VertexArena()
        self.indices = IndexArena()

    def encode_data(self) -> bytes:
        indices_data = self.indices.encode_data()
        stroke_data = self.strokes.encode_data()
        vertices_data = self.vertices.encode_data()
        stroke_point_attributes_data = self.stroke_point_attributes.encode_data()
        mesh_vertex_attributes_data = self.mesh_vertex_attributes.encode_data()
        stroke_data_offset = 0
        indices_offset = stroke_data_offset + len(stroke_data)
        vertices_offset = indices_offset + len(indices_data)
        stroke_point_attributes_data_offset = vertices_offset + len(vertices_data)
        mesh_vertex_attributes_data_length = stroke_point_attributes_data_offset + len(
            stroke_point_attributes_data
        )
        return bytes().join(
            [
                struct.pack("<I", stroke_data_offset),
                struct.pack("<I", indices_offset),
                struct.pack("<I", vertices_offset),
                struct.pack("<I", stroke_point_attributes_data_offset),
                struct.pack("<I", mesh_vertex_attributes_data_length),
                stroke_data,
                indices_data,
                vertices_data,
                stroke_point_attributes_data,
                mesh_vertex_attributes_data,
            ]
        )


def get_evaluated_geometry(
    frame: int, obj: Object, layer: int, context: Context
) -> tuple[GeometrySet, Object]:
    temp_mesh_data_block = bpy.data.meshes.new("TEMP_MESH")
    temp_obj = bpy.data.objects.new("TEMP", temp_mesh_data_block)
    context.collection.objects.link(temp_obj)
    with context.temp_override(
        selected_objects=[temp_obj], object=temp_obj, active_object=temp_obj
    ):
        collection = context.collection
        assert collection is not None
        context.scene.frame_set(frame)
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
        geo_node_modifier.properties.inputs.Socket_9.value = collection.grease_pencil_export_fill_method  # type: ignore
        # Fill Rule Input
        geo_node_modifier.properties.inputs.Socket_10.value = collection.grease_pencil_export_fill_rule  # type: ignore
        # Resample Curves Input
        geo_node_modifier.properties.inputs.Socket_6.value = collection.grease_pencil_export_resample_curves  # type: ignore
        # Resample Method
        geo_node_modifier.properties.inputs.Socket_4.value = collection.grease_pencil_export_resample_mode  # type: ignore
        # Resample Count
        geo_node_modifier.properties.inputs.Socket_7.value = collection.grease_pencil_export_resample_count  # type: ignore
        # Resample Length
        geo_node_modifier.properties.inputs.Socket_3.value = collection.grease_pencil_export_resample_length  # type: ignore

        depsgraph: bpy.types.Depsgraph = bpy.context.evaluated_depsgraph_get()
        object_eval = depsgraph.id_eval_get(temp_obj)
        data = object_eval.evaluated_geometry()
        return data, temp_obj


class GreasyDrawing:
    def __init__(self) -> None:
        self.fills = []
        self.meshes = []


class GreasyFrame:
    def __init__(self, index: int) -> None:
        self.frame_index = index
        self.objects = []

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
                frame.frame_number, obj, layer_index, context
            )
            print("GOT GEO")
            # drawing = frame.drawing
            return
        finally:
            if temp_obj != None:
                bpy.data.objects.remove(temp_obj)

    def merge(self, other: Self):
        pass

    def encode_data(self) -> bytes:
        return bytes()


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


class GreasyStrokeMaterialDefinition:
    def __init__(self, material: Material) -> None:
        self.name = material.name
        assert material.grease_pencil is not None
        grease_pencil_material = material.grease_pencil
        self.alignment_mode = 0
        if grease_pencil_material.alignment_mode == "OBJECT":
            self.alignment_mode = 1
        elif grease_pencil_material.alignment_mode == "FIXED":
            self.alignment_mode = 2
        self.alignment_rotation = grease_pencil_material.alignment_rotation
        grease_pencil_material.color
        self.fill_style = 0
        if grease_pencil_material.fill_style == "GRADIENT":
            self.fill_style = 1
        elif grease_pencil_material.fill_style == "TEXTURE":
            self.fill_style = 2
            self.fill_texture = grease_pencil_material.fill_image

    def encode_data(self) -> bytes:
        return bytes()


class GreasyMeshMaterialDefinition:
    def __init__(self, material: Material) -> None:
        self.name = material.name
        if material.grease_pencil is not None:
            grease_pencil_material = material.grease_pencil
            self.fill_style = 0
            self.fill_texture
            if grease_pencil_material.fill_style == "GRADIENT":
                self.fill_style = 1
            elif grease_pencil_material.fill_style == "TEXTURE":
                self.fill_style = 2
                self.fill_texture = grease_pencil_material.fill_image

    def encode_data(self) -> bytes:
        return bytes()


X = TypeVar("X")


def find_index(lst: list[X], matches: Callable[[X], bool]) -> int:
    for i, l in enumerate(lst):
        if matches(l):
            return i
    return -1


class GreasyObjectDefinition:
    def __init__(
        self,
        name: str,
        materials: IDMaterials,
        layers: GreasePencilv3Layers,
        context: Context,
        obj: Object,
        greasy_mesh_materials: list[GreasyMeshMaterialDefinition],
        greasy_stroke_materials: list[GreasyStrokeMaterialDefinition],
        greasy_frames: dict[int, GreasyFrame],
        greasy_areans: GreasyArenas,
    ) -> None:
        self.name = name
        self.layers = []
        self.stroke_materials = []
        self.mesh_materials = []
        for material in materials:
            if material is not None:
                name = material.name

                def matches_mesh_material(x: GreasyMeshMaterialDefinition) -> bool:
                    return x.name == name

                def matches_stroke_material(x: GreasyStrokeMaterialDefinition) -> bool:
                    return x.name == name

                self.stroke_materials.append(material.name)
                self.stroke_materials.append(
                    find_index(
                        greasy_stroke_materials,
                        matches_stroke_material,
                    )
                )
                self.mesh_materials.append(
                    find_index(
                        greasy_mesh_materials,
                        matches_mesh_material,
                    )
                )
            else:
                self.mesh_materials.append(-1)
                self.stroke_materials.append(-1)
        for layer in layers:
            self.layers.append(GreasyGreasePencilLayerDefinition(layer.name, layer))

        for frame in self.build_frames(obj, layers, context).values():
            if frame.frame_index not in greasy_frames:
                greasy_frames[frame.frame_index] = frame
            else:
                greasy_frames[frame.frame_index].merge(frame)

    def build_frames(
        self, obj: Object, layers: GreasePencilv3Layers, context: Context
    ) -> dict[int, GreasyFrame]:
        result: dict[int, GreasyFrame] = {}
        for layer_index, layer in enumerate(layers):
            frames = layer.frames
            if frames == None:
                continue
            for frame in layer.frames:
                current_greasy_frame = None
                if frame.frame_number not in result:
                    current_greasy_frame = GreasyFrame(frame.frame_number)
                    result[frame.frame_number] = current_greasy_frame
                else:
                    current_greasy_frame = result[frame.frame_number]
                current_greasy_frame.add_layer(obj, layer_index, layer, frame, context)
        return result

    def encode_data(self) -> bytes:
        return bytes()


class GreasyFile:
    def __init__(
        self,
        collection: Collection,
        frame_range: Sequence[int],
        context: Context,
    ):
        self.stroke_materials: list[GreasyStrokeMaterialDefinition] = []
        self.mesh_materials: list[GreasyMeshMaterialDefinition] = []
        self.objects: list[GreasyObjectDefinition] = []
        frames = {}
        self.textures = TextureArena()
        self.arenas = GreasyArenas()
        for obj in collection.all_objects:
            assert obj is not None
            if obj.type != "GREASEPENCIL":
                continue
            assert isinstance(obj.data, GreasePencil)
            grease_pencil_data: GreasePencil = obj.data
            # Add materials
            for material_slot in obj.material_slots:
                if material_slot.material is None:
                    continue
                mat = material_slot.material
                mesh_material: GreasyMeshMaterialDefinition | None = None
                for m in self.mesh_materials:
                    if m.name == mat.name:
                        mesh_material = m
                        break
                if mesh_material == None:
                    mesh_material = GreasyMeshMaterialDefinition(mat)
                    self.mesh_materials.append(mesh_material)
                stroke_material: None | GreasyStrokeMaterialDefinition = None
                for m in self.stroke_materials:
                    if m.name == mat.name:
                        stroke_material = m
                        break
                if stroke_material == None:
                    stroke_material = GreasyStrokeMaterialDefinition(mat)
                    self.stroke_materials.append(stroke_material)
            greasy_object = GreasyObjectDefinition(
                obj.name,
                grease_pencil_data.materials,
                grease_pencil_data.layers,
                context,
                obj,
                self.mesh_materials,
                self.stroke_materials,
                frames,
                self.arenas,
            )

            self.objects.append(greasy_object)

        def get_frame_key(item: GreasyFrame):
            return item.frame_index

        self.frames = sorted(frames, key=get_frame_key)

    def encode_data(self) -> bytes:
        # Magic string and version header
        major_version: bytes = struct.pack("<H", 0)
        buffer = bytes().join(["GREASY".encode("UTF-8"), major_version])
        # Front Matter
        temp_buffer = []

        def get_length(lst: list) -> bytes:
            return struct.pack("<I", len(lst))

        temp_buffer.append(get_length(self.mesh_materials))
        for o in self.mesh_materials:
            temp_buffer.append(o.encode_data())
        buffer = buffer.join(temp_buffer)
        temp_buffer = [get_length(self.stroke_materials)]

        for o in self.stroke_materials:
            temp_buffer.append(o.encode_data())
        buffer = buffer.join(temp_buffer)

        temp_buffer = [get_length(self.objects)]
        for o in self.objects:
            temp_buffer.append(o.encode_data())
        buffer = buffer.join(temp_buffer)

        # TODO: Textures encoding
        # buffer = buffer.join(temp_buffer)

        # Frames
        for o in self.frames:
            temp_buffer.append(o.encode_data())
        buffer = buffer.join(temp_buffer)

        # Arenas
        buffer = buffer.join([self.arenas.encode_data()])

        return buffer
