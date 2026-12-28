from abc import ABC, abstractmethod
from csv import Error
from itertools import repeat
from math import ceil
from typing import (
    Any,
    Generic,
    Iterable,
    Iterator,
    Literal,
    Self,
    Sequence,
    TypeVar,
    Callable,
    Union,
)
from xmlrpc.client import Boolean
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


class GreasyEncodable(ABC):
    @abstractmethod
    def encode_data(self) -> bytes:
        """Encodes values to data."""


class GreasySizable(GreasyEncodable, ABC):
    def get_byte_size(self) -> int:
        """Returns size of data in bytes"""
        return len(self.encode_data())


TEncodable = TypeVar("TEncodable", GreasyEncodable, GreasyEncodable)
TSizable = TypeVar("TSizable", GreasySizable, GreasySizable)


class GreasyArray(GreasySizable, Generic[TEncodable]):
    def __init__(self) -> None:
        super().__init__()
        self.values: list[TEncodable] = []

    def encode_data(self) -> bytes:
        count = struct.pack("<I", len(self.values))
        result = bytes().join([count])
        for value in self.values:
            result = result.join([value.encode_data()])
        return result

    def __iter__(self) -> Iterator[TEncodable]:
        return self.values.__iter__()

    def append(self, value: TEncodable):
        self.values.append(value)


class GreasySized(GreasySizable, Generic[TSizable]):
    def __init__(self, value: TSizable) -> None:
        super().__init__()
        self.value: TSizable = value

    def get_value(self) -> TSizable:
        return self.value

    def encode_data(self) -> bytes:
        size = struct.pack("<I", self.value.get_byte_size())
        result = bytes().join([size, self.value.encode_data()])
        return result

    def get_byte_size(self) -> int:
        # Size of value plus 4 bytes for encoding the size of the value
        return self.value.get_byte_size() + 4


class GreasyBuffer(GreasySizable, Generic[TSizable]):
    def __init__(self) -> None:
        super().__init__()
        self.cached_value: None | bytes = None
        self.values: list[TSizable] = []

    def append(self, value: TSizable) -> None:
        self.cached_value = None
        self.values.append(value)

    def encode_data(self) -> bytes:
        buffer_value = bytes()
        for value in self.values:
            buffer_value = buffer_value.join([value.encode_data()])
        size = struct.pack("<I", len(buffer_value))
        self.cached_value = bytes().join([size, buffer_value])
        return self.cached_value

    def get_byte_size(self) -> int:
        if self.cached_value != None:
            return len(self.cached_value)
        return len(self.encode_data())


class GreasyOpaqueBuffer(GreasySizable):
    def __init__(self) -> None:
        super().__init__()
        self.values: bytes = bytes()

    def append_bytes(self, value: bytes) -> None:
        self.values = self.values.join([value])

    def append_encodable(self, value: GreasyEncodable) -> None:
        self.values = self.values.join([value.encode_data()])

    def encode_data(self) -> bytes:
        size = len(self.values)
        return bytes().join([struct.pack("<I", size), self.values])

    def get_byte_size(self) -> int:
        return len(self.values) + 4


TFloatPrecision = TypeVar("TFloatPrecision", Literal[2], Literal[4])
F16_FORMAT = "<e"
F32_FORMAT = "<f"


class GreasyVec2(GreasySizable, Generic[TFloatPrecision]):
    def __init__(self, precision: TFloatPrecision, value: tuple[float, float]) -> None:
        super().__init__()
        self.precision = precision
        self.value = value

    def get_byte_size(self) -> int:
        return self.precision * 2

    def encode_data(self) -> bytes:
        if self.precision == 2:
            return bytes().join(
                [
                    struct.pack(F16_FORMAT, self.value[0]),
                    struct.pack(F16_FORMAT, self.value[1]),
                ]
            )
        elif self.precision == 4:
            return bytes().join(
                [
                    struct.pack(F32_FORMAT, self.value[0]),
                    struct.pack(F32_FORMAT, self.value[1]),
                ]
            )
        else:
            raise Error("UNSUPPORTED PRECISION")


class GreasyVec3(GreasySizable, Generic[TFloatPrecision]):
    def __init__(
        self, precision: TFloatPrecision, value: tuple[float, float, float]
    ) -> None:
        super().__init__()
        self.precision = precision
        self.value = value

    def get_byte_size(self) -> int:
        return self.precision * 3

    def encode_data(self) -> bytes:
        if self.precision == 2:
            return bytes().join(
                [
                    struct.pack(F16_FORMAT, self.value[0]),
                    struct.pack(F16_FORMAT, self.value[1]),
                    struct.pack(F16_FORMAT, self.value[2]),
                ]
            )
        elif self.precision == 4:
            return bytes().join(
                [
                    struct.pack(F32_FORMAT, self.value[0]),
                    struct.pack(F32_FORMAT, self.value[1]),
                    struct.pack(F32_FORMAT, self.value[2]),
                ]
            )
        else:
            raise Error("UNSUPPORTED PRECISION")


class GreasyVec4(GreasySizable, Generic[TFloatPrecision]):
    def __init__(
        self, precision: TFloatPrecision, value: tuple[float, float, float, float]
    ) -> None:
        super().__init__()
        self.precision = precision
        self.value = value

    def get_byte_size(self) -> int:
        return self.precision * 4

    def encode_data(self) -> bytes:
        if self.precision == 2:
            return bytes().join(
                [
                    struct.pack(F16_FORMAT, self.value[0]),
                    struct.pack(F16_FORMAT, self.value[1]),
                    struct.pack(F16_FORMAT, self.value[2]),
                    struct.pack(F16_FORMAT, self.value[3]),
                ]
            )
        elif self.precision == 4:
            return bytes().join(
                [
                    struct.pack(F32_FORMAT, self.value[0]),
                    struct.pack(F32_FORMAT, self.value[1]),
                    struct.pack(F32_FORMAT, self.value[2]),
                    struct.pack(F32_FORMAT, self.value[3]),
                ]
            )
        else:
            raise Error("UNSUPPORTED PRECISION")


class GreasyU8(GreasySizable):
    def __init__(self, value: int) -> None:
        super().__init__()
        self.value = value

    def encode_data(self) -> bytes:
        return struct.pack("<B", self.value)

    def get_byte_size(self) -> int:
        return 1


class GreasyU16(GreasySizable):
    def __init__(self, value: int) -> None:
        super().__init__()
        self.value = value

    def encode_data(self) -> bytes:
        return struct.pack("<H", self.value)

    def get_byte_size(self) -> int:
        return 2


class GreasyF32(GreasySizable):
    def __init__(self, value: float) -> None:
        super().__init__()
        self.value = value

    def encode_data(self) -> bytes:
        return struct.pack("<f", self.value)

    def get_byte_size(self) -> int:
        return 4


class GreasyF16(GreasySizable):
    def __init__(self, value: float) -> None:
        super().__init__()
        self.value = value

    def encode_data(self) -> bytes:
        return struct.pack("<3", self.value)

    def get_byte_size(self) -> int:
        return 2


class GreasyU32(GreasySizable):
    def __init__(self, value: int) -> None:
        super().__init__()
        self.value = value

    def encode_data(self) -> bytes:
        return struct.pack("<I", self.value)

    def get_byte_size(self) -> int:
        return 4


class GreasyI8(GreasySizable):
    def __init__(self, value: int) -> None:
        super().__init__()
        self.value = value

    def encode_data(self) -> bytes:
        return struct.pack("<b", self.value)

    def get_byte_size(self) -> int:
        return 1


class GreasyI16(GreasySizable):
    def __init__(self, value: int) -> None:
        super().__init__()
        self.value = value

    def encode_data(self) -> bytes:
        return struct.pack("<h", self.value)

    def get_byte_size(self) -> int:
        return 2


class GreasyI32(GreasySizable):
    def __init__(self, value: int) -> None:
        super().__init__()
        self.value = value

    def encode_data(self) -> bytes:
        return struct.pack("<i", self.value)

    def get_byte_size(self) -> int:
        return 4


class GreasyU8Flags(GreasySizable):
    def __init__(self) -> None:
        super().__init__()
        self.values = [
            False,
            False,
            False,
            False,
            False,
            False,
            False,
            False,
        ]

    def __getitem__(self, idx: int) -> bool:
        if idx > 7:
            raise IndexError()
        return self.values[idx]

    def __setitem__(self, idx: int, value: bool):
        if idx > 7:
            raise IndexError()
        self.values[idx] = value

    def encode_data(self) -> bytes:
        value = 0
        for i, v in enumerate(self.values):
            if not v:
                continue
            value |= 1 << i
        return struct.pack("<B", value)

    def get_byte_size(self) -> int:
        return 1


class GreasyString(GreasySizable):
    def __init__(self, value: str) -> None:
        super().__init__()
        self.value = value

    def encode_data(self) -> bytes:
        data = self.value.encode("utf-8")
        return bytes().join([GreasyU32(len(data)).encode_data(), data])


class GreasyStrokeAttributes(GreasySizable):
    def __init__(self) -> None:
        super().__init__()

    def get_byte_size(self) -> int:
        return 0

    def encode_data(self) -> bytes:
        return bytes()


class GreasyStrokePointAttributes(GreasySizable):
    def __init__(self) -> None:
        super().__init__()

    def get_byte_size(self) -> int:
        return 0

    def encode_data(self) -> bytes:
        return bytes()


class GreasyMeshAttributes(GreasySizable):
    def __init__(self) -> None:
        super().__init__()

    def get_byte_size(self) -> int:
        return 0

    def encode_data(self) -> bytes:
        return bytes()


class GreasyMeshVertexAttributes(GreasySizable):
    def __init__(self) -> None:
        super().__init__()

    def get_byte_size(self) -> int:
        return 0

    def encode_data(self) -> bytes:
        return bytes()


class GreasyBuffers(GreasySizable):
    def __init__(self) -> None:
        self.strokes: GreasyBuffer[GreasyStrokeAttributes] = GreasyBuffer()
        self.stroke_positions: GreasyBuffer[GreasyVec4[Literal[4]]] = GreasyBuffer()
        self.stroke_point_attributes: GreasyBuffer[GreasyStrokePointAttributes] = (
            GreasyBuffer()
        )
        self.meshes: GreasyBuffer[GreasyMeshAttributes] = GreasyBuffer()
        self.mesh_triangle_indices: GreasyBuffer[GreasyU32] = GreasyBuffer()
        self.mesh_vertex_positions: GreasyBuffer[GreasyVec4[Literal[4]]] = (
            GreasyBuffer()
        )
        self.mesh_vertex_attributes: GreasyBuffer[GreasyMeshVertexAttributes] = (
            GreasyBuffer()
        )

    def encode_data(self) -> bytes:
        return bytes().join(
            [
                self.strokes.encode_data(),
                self.stroke_positions.encode_data(),
                self.stroke_point_attributes.encode_data(),
                self.meshes.encode_data(),
                self.mesh_triangle_indices.encode_data(),
                self.mesh_vertex_positions.encode_data(),
                self.mesh_vertex_attributes.encode_data(),
            ]
        )

    def get_byte_size(self) -> int:
        return (
            self.strokes.get_byte_size()
            + self.stroke_positions.get_byte_size()
            + self.stroke_point_attributes.get_byte_size()
            + self.meshes.get_byte_size()
            + self.mesh_triangle_indices.get_byte_size()
            + self.mesh_vertex_positions.get_byte_size()
            + self.mesh_vertex_attributes.get_byte_size()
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


class GreasyFrameLayer(GreasySizable):
    def __init__(
        self,
        layer_index: int,
        stroke_count: int,
        stroke_point_count: int,
        mesh_count: int,
        mesh_triangle_count: int,
        mesh_point_count: int,
    ) -> None:
        self.layer_index = GreasyU32(layer_index)
        self.stroke_count = GreasyU32(stroke_count)
        self.stroke_point_count = GreasyU32(stroke_point_count)
        self.mesh_count = GreasyU32(mesh_count)
        self.mesh_triangle_count = GreasyU32(mesh_triangle_count)
        self.mesh_point_count = GreasyU32(mesh_point_count)

    def get_byte_size(self) -> int:
        return (
            self.layer_index.get_byte_size()
            + self.stroke_count.get_byte_size()
            + self.stroke_point_count.get_byte_size()
            + self.mesh_count.get_byte_size()
            + self.mesh_triangle_count.get_byte_size()
            + self.mesh_point_count.get_byte_size()
        )

    def encode_data(self) -> bytes:
        return bytes().join(
            [
                self.layer_index.encode_data(),
                self.stroke_count.encode_data(),
                self.stroke_point_count.encode_data(),
                self.mesh_count.encode_data(),
                self.mesh_triangle_count.encode_data(),
                self.mesh_point_count.encode_data(),
            ]
        )


class GreasyFrame(GreasySizable):
    def __init__(self, frame_number: int) -> None:
        self.frame_number = GreasyU32(frame_number)
        self.layers: GreasyArray[GreasySized[GreasyFrameLayer]] = GreasyArray()
        self.buffers = GreasyBuffers()

    def get_byte_size(self) -> int:
        return (
            self.frame_number.get_byte_size()
            + self.layers.get_byte_size()
            + self.buffers.get_byte_size()
        )

    def add_layer(
        self,
        obj: Object,
        layer_index: int,
        layer: GreasePencilLayer,
        frame: GreasePencilFrame,
        context: Context,
    ) -> None:
        assert obj is not None
        temp_obj = None
        try:
            geo, temp_obj = get_evaluated_geometry(
                frame.frame_number, obj, layer_index, context
            )
            print("GOT GEO")
            # drawing = frame.drawing
            # TODO: Add layer data to buffers
            return
        finally:
            if temp_obj != None:
                bpy.data.objects.remove(temp_obj)

    def encode_data(self) -> bytes:
        return bytes().join(
            [
                self.frame_number.encode_data(),
                self.layers.encode_data(),
                self.buffers.encode_data(),
            ]
        )


class GreasyLayerMask(GreasySizable):
    def __init__(self, layer_index: int, invert: bool) -> None:
        self.layer_index = GreasyU32(layer_index)
        self.flags = GreasyU8Flags()
        self.flags[0] = invert

    def get_byte_size(self) -> int:
        return 4 + 4

    def encode_data(self) -> bytes:
        return bytes().join([self.layer_index.encode_data(), self.flags.encode_data()])


class GreasyLayerDefinition(GreasySizable):
    def __init__(
        self,
        name: str,
        layer: GreasePencilLayer,
        object_index: int,
        greasy_layers: list[Self],
    ) -> None:
        self.name = GreasyString(name)
        # layer.blend_mode
        # TODO: Map blend mode
        self.blend_mode = GreasyU8(0)
        self.opacity = GreasyF32(layer.opacity)
        self.translation = GreasyVec3(
            4,
            (
                layer.translation.x,
                layer.translation.y,
                layer.translation.z,
            ),
        )
        self.object_index = GreasyU32(object_index)
        self.rotation_euler = GreasyVec3(
            4, (layer.rotation.x, layer.rotation.y, layer.rotation.z)
        )
        self.scale = GreasyVec3(4, (layer.scale.x, layer.scale.y, layer.scale.z))
        self.tint_color = GreasyVec4(4, (layer.tint_color.r, layer.tint_color.g, layer.tint_color.b, 1))
        self.tint_factor = GreasyF32(layer.tint_factor)
        self.radius_offset = GreasyF32(layer.radius_offset)
        self.flags = GreasyU8Flags()
        self.flags[0] = layer.use_lights
        self.masks: GreasyArray[GreasySized[GreasyLayerMask]] = GreasyArray()
        if layer.use_masks:
            for mask_layer in layer.mask_layers:
                if mask_layer.hide:
                    continue

                def find_layer_mask(item: GreasyLayerDefinition) -> bool:
                    return (
                        item.name == mask_layer.name
                        and item.object_index == self.object_index
                    )

                index = find_index(greasy_layers, find_layer_mask)\                
                self.masks.append(GreasySized(GreasyLayerMask(index, mask_layer.invert)))

    def encode_data(self) -> bytes:
        return bytes().join(
            [
                self.name.encode_data(),
                self.object_index.encode_data(),
                self.blend_mode.encode_data(),
                self.flags.encode_data(),
                self.opacity.encode_data(),
                self.translation.encode_data(),
                self.rotation_euler.encode_data(),
                self.scale.encode_data(),
                self.tint_color.encode_data(),
                self.tint_factor.encode_data(),
                self.radius_offset.encode_data(),
                self.masks.encode_data()
            ]
        )

    def get_byte_size(self) -> int:        
        return (
            self.name.get_byte_size() +
            self.object_index.get_byte_size() +
            self.blend_mode.get_byte_size() +
            self.flags.get_byte_size() +
            self.opacity.get_byte_size() +
            self.translation.get_byte_size() +
            self.rotation_euler.get_byte_size() +
            self.scale.get_byte_size() +
            self.tint_color.get_byte_size() +
            self.tint_factor.get_byte_size() +
            self.radius_offset.get_byte_size() +
            self.masks.get_byte_size() 
        )

class GreasyStrokeMaterialDefinition(GreasySized):
    def __init__(self, material: Material) -> None:
        self.name = GreasyString(material.name)
        assert material.grease_pencil is not None
        grease_pencil_material = material.grease_pencil
        self.alignment = GreasyU8(0)
        if grease_pencil_material.alignment_mode == "OBJECT":
            self.alignment = GreasyU8(1)
        elif grease_pencil_material.alignment_mode == "FIXED":
            self.alignment = GreasyU8(2)
        self.rotation = grease_pencil_material.alignment_rotation
        self.base_color = GreasyVec4(4, (grease_pencil_material.color[0],grease_pencil_material.color[1], grease_pencil_material.color[2], grease_pencil_material.color[3]))
        self.fill_style = GreasyU8(0)
        if grease_pencil_material.fill_style == "GRADIENT":
            self.fill_style = GreasyU8(1)
        elif grease_pencil_material.fill_style == "TEXTURE":
            self.fill_style = GreasyU8(2)
            self.fill_texture = grease_pencil_material.fill_image

    def encode_data(self) -> bytes:
        return bytes().join([

        ])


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
        layers: GreasePencilv3Layers,
        context: Context,
        obj: Object,
        greasy_objects: list[Self],
        greasy_layers: list[GreasyLayerDefinition],
        greasy_frames: dict[int, GreasyFrame],
    ) -> None:
        self.object_index = len(greasy_objects)
        self.name = name
        self.layer_map = {}
        for i, layer in enumerate(layers):
            greasy_layers.append(
                GreasyLayerDefinition(
                    layer.name, layer, self.object_index, greasy_layers
                )
            )
        self.build_frames(obj, layers, context, greasy_layers, greasy_frames)

    def build_frames(
        self,
        obj: Object,
        layers: GreasePencilv3Layers,
        context: Context,
        greasy_layers: list[GreasyLayerDefinition],
        greasy_frames: dict[int, GreasyFrame],
    ):
        for layer_index, layer in enumerate(layers):
            frames = layer.frames
            if frames == None:
                continue
            for frame in layer.frames:
                current_greasy_frame = None
                if frame.frame_number not in greasy_frames:
                    current_greasy_frame = GreasyFrame(frame.frame_number)
                    greasy_frames[frame.frame_number] = current_greasy_frame
                else:
                    current_greasy_frame = greasy_frames[frame.frame_number]
                current_greasy_frame.add_layer(obj, layer_index, layer, frame, context)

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
        self.layers: list[GreasyLayerDefinition] = []
        self.frame_time = 1.0 / (
            context.scene.render.fps / context.scene.render.fps_base
        )
        frames = {}
        self.textures = GreasyOpaqueBuffer()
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
                grease_pencil_data.layers,
                context,
                obj,
                self.objects,
                self.layers,
                frames,
            )

            self.objects.append(greasy_object)

        def get_frame_key(item: GreasyFrame):
            return item.frame_number

        self.frames = sorted(frames, key=get_frame_key)

    def encode_data(self) -> bytes:
        # Magic string and version header
        major_version: bytes = struct.pack("<H", 0)
        self.frame_time: bytes = struct.pack("<f", self.frame_time)
        buffer = bytes().join([b"GREASY", major_version])
        # TODO: Append frame_time

        # bpy.context.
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

        # Textures
        buffer = buffer.join([self.textures.encode_data()])

        # Frames
        temp_buffer = []
        for o in self.frames:
            temp_buffer.append(o.encode_data())
        buffer = buffer.join(temp_buffer)

        return buffer
