from abc import ABC, abstractmethod
from typing import (
    Generic,
    Iterator,
    Literal,
    Self,
    TypeVar,
    Callable,
    final,
)
import bmesh
import bpy
import struct
from bpy.types import (
    Attribute,
    Image,
    IntAttributeValue,
    MaterialGPencilStyle,
    Modifier,
    NodesModifier,
    Context,
    GreasePencilFrame,
    GreasePencilLayer,
    Collection,
    Material,
    Object,
    GreasePencil,
    GeometrySet,
    bpy_prop_collection,
)
from .blend_loader import load_grease_pencil_to_mesh_node_tree


class Error(Exception):
    def __init__(self, message: str) -> None:
        self.message = message


GRADIENT_TYPE = {"LINEAR": 0, "RADIAL": 1}
GRADIENT_COLOR_MODE = {"RGB": 0, "HSV": 1, "HSL": 2}
GRADIENT_INTERPOLATION = {
    "EASE": 0,
    "CARDINAL": 1,
    "LINEAR": 2,
    "B_SPLINE": 3,
    "CONSTANT": 4,
    "NEAR": 5,
    "FAR": 6,
    "CLOCKWISE": 7,
    "COUNTER_CLOCKWISE": 8,
}
TEXTURE_FORMAT = {
    "JPEG": 0,
    "OPEN_EXR": 1,
    "PNG": 2,
    "WEBP": 3,
    "AVIF": 4,
    "BMP": 5,
    "TARGA": 6,
    "TARGA_RAW": 7,
    "TIFF": 8,
}
FILL_STYLE = {"SOLID": 0, "GRADIENT": 1, "TEXTURE": 2, "CUSTOM": 3}
LINE_TYPE = {"LINE": 0, "DOTS": 1, "SQUARES": 2}
LINE_STYLE = {
    "SOLID": 0,
    "TEXTURE": 1,
}
LINE_PLACEMENT = {"COUNT": 0, "RADIUS": 1, "DENSITY": 2}
LINE_ALIGNMENT = {"PATH": 0, "OBJECT": 1, "FIXED": 2}
STROKE_DEPTH_ORDER = {"ORDER_2D_LAYERS": 0, "ORDER_3D_LOCATION": 1}
BLEND_MODE = {
    "REGULAR": 0,
    "HARDLIGHT": 1,
    "ADD": 2,
    "SUBTRACT": 3,
    "MULTIPLY": 4,
    "DIVIDE": 5,
}
CURVE_TYPE = {"POLY": 0, "BEZIER": 1, "CATMUL_ROM": 2, "NURBS": 3}


class GreasyEncodable(ABC):
    @abstractmethod
    def encode_data(self) -> bytes:
        """Encodes values to data."""


class GreasySizable(GreasyEncodable, ABC):
    def get_byte_size(self) -> int:
        """Returns size of data in bytes"""
        return len(self.encode_data())


TEncodable = TypeVar("TEncodable", bound=GreasyEncodable)
TSizable = TypeVar("TSizable", bound=GreasySizable)


class GreasyArray(GreasySizable, Generic[TEncodable]):
    def __init__(self) -> None:
        super().__init__()
        self.values: list[TEncodable] = []

    def __len__(self):
        return len(self.values)

    def __getitem__(self, idx: int) -> TEncodable:
        return self.values[idx]

    def encode_data(self) -> bytes:
        result = GreasyU32(len(self.values)).encode_data()
        for value in self.values:
            result += value.encode_data()
        return result

    def __iter__(self) -> Iterator[TEncodable]:
        return self.values.__iter__()

    def append(self, value: TEncodable):
        self.values.append(value)


class GreasySized(GreasySizable, Generic[TSizable]):
    def __init__(self, value: TSizable) -> None:
        super().__init__()
        self._value: TSizable = value

    def get_value(self) -> TSizable:
        return self._value

    def set_value(self, value: TSizable):
        self._value = value

    def encode_data(self) -> bytes:
        size = GreasyU32(self._value.get_byte_size())
        return size.encode_data() + self._value.encode_data()

    def get_byte_size(self) -> int:
        # Size of value plus 4 bytes for encoding the size of the value
        return self._value.get_byte_size() + 4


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
            buffer_value += value.encode_data()
        size = struct.pack("<I", len(buffer_value))
        self.cached_value = size + buffer_value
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
        self.values += value

    def append_encodable(self, value: GreasyEncodable) -> None:
        self.values += value.encode_data()

    def encode_data(self) -> bytes:
        size = len(self.values)
        return struct.pack("<I", size) + self.values

    def get_byte_size(self) -> int:
        return len(self.values) + 4


TFloatPrecision = TypeVar("TFloatPrecision", bound=Literal[2, 4])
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
            return struct.pack(F16_FORMAT, self.value[0]) + struct.pack(
                F16_FORMAT, self.value[1]
            )
        elif self.precision == 4:
            return struct.pack(F32_FORMAT, self.value[0]) + struct.pack(
                F32_FORMAT, self.value[1]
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
            return (
                struct.pack(F16_FORMAT, self.value[0])
                + struct.pack(F16_FORMAT, self.value[1])
                + struct.pack(F16_FORMAT, self.value[2])
            )
        elif self.precision == 4:
            return (
                struct.pack(F32_FORMAT, self.value[0])
                + struct.pack(F32_FORMAT, self.value[1])
                + struct.pack(F32_FORMAT, self.value[2])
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
            return (
                struct.pack(F16_FORMAT, self.value[0])
                + struct.pack(F16_FORMAT, self.value[1])
                + struct.pack(F16_FORMAT, self.value[2])
                + struct.pack(F16_FORMAT, self.value[3])
            )
        elif self.precision == 4:
            return (
                struct.pack(F32_FORMAT, self.value[0])
                + struct.pack(F32_FORMAT, self.value[1])
                + struct.pack(F32_FORMAT, self.value[2])
                + struct.pack(F32_FORMAT, self.value[3])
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
        return struct.pack(F32_FORMAT, self.value)

    def get_byte_size(self) -> int:
        return 4


class GreasyF16(GreasySizable):
    def __init__(self, value: float) -> None:
        super().__init__()
        self.value = value

    def encode_data(self) -> bytes:
        return struct.pack(F16_FORMAT, self.value)

    def get_byte_size(self) -> int:
        return 2


class GreasyU32(GreasySizable):
    def __init__(self, value: int) -> None:
        super().__init__()
        self.value = int(value)

    def encode_data(self) -> bytes:
        return struct.pack("<I", self.value)

    def get_byte_size(self) -> int:
        return 4


class GreasyByteColor(GreasySizable):
    def __init__(self, value: tuple[float, float, float, float]) -> None:
        super().__init__()
        self.value = [
            int(value[0] * 255),
            int(value[1] * 255),
            int(value[2] * 255),
            int(value[3] * 255),
        ]

    def encode_data(self) -> bytes:
        return struct.pack("<BBBB", *self.value)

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
        return GreasyU32(len(data)).encode_data() + data


class GreasyGradientStop(GreasySizable):
    def __init__(self, position: float, alpha: float, color: GreasyVec4) -> None:
        super().__init__()
        self.position = GreasyF32(position)
        self.alpha = GreasyF32(alpha)
        self.color = color

    def encode_data(self) -> bytes:
        return (
            self.color.encode_data()
            + self.alpha.encode_data()
            + self.position.encode_data()
        )

    def get_byte_size(self) -> int:
        return (
            self.color.get_byte_size()
            + self.alpha.get_byte_size()
            + self.position.get_byte_size()
        )


class GreasyGradient(GreasySizable):
    def __init__(self, grease_pencil_material: MaterialGPencilStyle) -> None:
        super().__init__()
        assert grease_pencil_material.gradient is not None
        gradient = grease_pencil_material.gradient
        self.type = GreasyU8(GRADIENT_TYPE[grease_pencil_material.gradient_type])
        self.color_mode = GreasyU8(GRADIENT_COLOR_MODE[gradient.color_mode])
        self.interpolation = GreasyU8(0)
        if self.type == GRADIENT_TYPE["LINEAR"]:
            self.interpolation = GreasyU8(
                GRADIENT_INTERPOLATION[gradient.interpolation]
            )
        elif self.type == GRADIENT_TYPE["RADIAL"]:
            self.interpolation = GreasyU8(
                GRADIENT_INTERPOLATION[gradient.hue_interpolation]
            )
        self.stops: GreasyArray[GreasySized[GreasyGradientStop]] = GreasyArray()
        for s in gradient.elements:
            alpha = s.alpha
            position = s.position
            color = GreasyVec4(4, (s.color[0], s.color[1], s.color[2], s.color[3]))  # type: ignore
            self.stops.append(GreasySized(GreasyGradientStop(position, alpha, color)))

    def encode_data(self) -> bytes:
        return (
            self.type.encode_data()
            + self.color_mode.encode_data()
            + self.interpolation.encode_data()
            + self.stops.encode_data()
        )

    def get_byte_size(self) -> int:
        return (
            self.type.get_byte_size()
            + self.color_mode.get_byte_size()
            + self.interpolation.get_byte_size()
            + self.stops.get_byte_size()
        )


class GreasyTextureDefinition(GreasySizable):
    def __init__(self, texture_buffers: GreasyOpaqueBuffer, image: Image) -> None:
        super().__init__()
        self.name = GreasyString(image.name)
        if image.file_format not in TEXTURE_FORMAT:
            raise Error(f"{image.file_format} is not a supported format")
        self.texture_format = GreasyU8(TEXTURE_FORMAT[image.file_format])
        self.texture_size = GreasyU32(0)
        packed_file = image.packed_file
        if packed_file is None:
            temp = image.copy()
            if temp is None:
                raise Error(f"Unable to create a copy of datablock {image.name}")
            try:
                temp.pack()
                packed_file = temp.packed_file
                if packed_file is None:
                    raise Error(f"Unable to populate buffer with {image.name}")
                self.texture_size = GreasyU32(packed_file.size)
                texture_buffers.append_bytes(packed_file.data)
            finally:
                bpy.data.images.remove(temp)
        else:
            self.texture_size = GreasyU32(packed_file.size)
            texture_buffers.append_bytes(packed_file.data)

    def encode_data(self) -> bytes:
        return (
            self.name.encode_data()
            + self.texture_format.encode_data()
            + self.texture_size.encode_data()
        )

    def get_byte_size(self) -> int:
        return (
            self.name.get_byte_size()
            + self.texture_format.get_byte_size()
            + self.texture_size.get_byte_size()
        )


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
        return (
            self.strokes.encode_data()
            + self.stroke_positions.encode_data()
            + self.stroke_point_attributes.encode_data()
            + self.meshes.encode_data()
            + self.mesh_triangle_indices.encode_data()
            + self.mesh_vertex_positions.encode_data()
            + self.mesh_vertex_attributes.encode_data()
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


class GreasyMeshMaterialDefinition(GreasySizable):
    def __init__(
        self,
        gradients: GreasyArray[GreasySized[GreasyGradient]],
        texture_buffer: GreasyOpaqueBuffer,
        textures: GreasyArray[GreasySized[GreasyTextureDefinition]],
        material: Material,
    ) -> None:
        self.name = GreasyString(material.name)
        self.fill_style = GreasyU8(FILL_STYLE["CUSTOM"])
        self.flags = GreasyU8Flags()
        self.base_color = GreasyVec4(4, (1, 1, 1, 1))
        self.blend = GreasyF32(0)
        self.offset = GreasyVec2(4, (0, 0))
        self.scale = GreasyVec2(4, (1, 1))
        self.rotation = GreasyF32(0)
        self.fill_index = GreasyU32(0)
        grease_pencil_material = material.grease_pencil
        if grease_pencil_material is not None:
            self.fill_style = GreasyU8(FILL_STYLE[grease_pencil_material.fill_style])
            self.flags[0] = grease_pencil_material.use_fill_holdout
            self.flags[1] = grease_pencil_material.texture_clamp
            self.base_color = GreasyVec4(4, (grease_pencil_material.fill_color[0], grease_pencil_material.fill_color[1], grease_pencil_material.fill_color[2], grease_pencil_material.fill_color[3]))  # type: ignore
            self.blend = GreasyF32(grease_pencil_material.mix_factor)
            self.offset = GreasyVec2(
                4,
                (
                    grease_pencil_material.texture_offset[0],
                    grease_pencil_material.texture_offset[1],
                ),
            )
            self.rotation = GreasyF32(grease_pencil_material.texture_angle)
            self.scale = GreasyVec2(
                4,
                (
                    grease_pencil_material.texture_scale[0],
                    grease_pencil_material.texture_scale[1],
                ),
            )
            if (
                grease_pencil_material.fill_style == "TEXTURE"
                and grease_pencil_material.fill_image is not None
            ):
                found_texture = False
                for i, t in enumerate(textures):
                    assert t is GreasySized[GreasyTextureDefinition]
                    assert t.value is GreasyTextureDefinition
                    if (
                        grease_pencil_material.fill_image is not None
                        and grease_pencil_material.fill_image.name == t.value.name
                    ):
                        found_texture = True
                        self.fill_index = GreasyU32(i)
                        break
                if not found_texture:
                    self.texture_index = GreasyU32(len(textures))
                    textures.append(
                        GreasySized(
                            GreasyTextureDefinition(
                                texture_buffer, grease_pencil_material.fill_image
                            )
                        )
                    )
            elif grease_pencil_material.fill_style == "GRADIENT":
                self.fill_index = GreasyU32(len(gradients))
                gradients.append(GreasySized(GreasyGradient(grease_pencil_material)))

    def encode_data(self) -> bytes:
        return (
            self.name.encode_data()
            + self.fill_style.encode_data()
            + self.flags.encode_data()
            + self.fill_index.encode_data()
            + self.base_color.encode_data()
            + self.blend.encode_data()
            + self.offset.encode_data()
            + self.rotation.encode_data()
            + self.scale.encode_data()
        )

    def get_byte_size(self) -> int:
        return (
            self.name.get_byte_size()
            + self.fill_style.get_byte_size()
            + self.flags.get_byte_size()
            + self.fill_index.get_byte_size()
            + self.base_color.get_byte_size()
            + self.blend.get_byte_size()
            + self.offset.get_byte_size()
            + self.rotation.get_byte_size()
            + self.scale.get_byte_size()
        )


class GreasyLayerMask(GreasySizable):
    def __init__(self, layer_index: int, invert: bool) -> None:
        self.layer_index = GreasyU32(layer_index)
        self.flags = GreasyU8Flags()
        self.flags[0] = invert

    def get_byte_size(self) -> int:
        return 4 + 4

    def encode_data(self) -> bytes:
        return self.layer_index.encode_data() + self.flags.encode_data()


class GreasyLayerDefinition(GreasySizable):
    def __init__(
        self,
        name: str,
        layer: GreasePencilLayer,
        object_index: int,
        greasy_layers: GreasyArray[GreasySized[Self]],
    ) -> None:
        self.name = GreasyString(name)
        self.blend_mode = GreasyU8(BLEND_MODE[layer.blend_mode])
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
        self.tint_color = GreasyVec4(
            4, (layer.tint_color.r, layer.tint_color.g, layer.tint_color.b, 1)
        )
        self.tint_factor = GreasyF32(layer.tint_factor)
        self.radius_offset = GreasyF32(layer.radius_offset)
        self.flags = GreasyU8Flags()
        self.flags[0] = layer.use_lights
        self.masks: GreasyArray[GreasySized[GreasyLayerMask]] = GreasyArray()
        if layer.use_masks:
            for mask_layer in layer.mask_layers:
                if mask_layer.hide:
                    continue

                def find_layer_mask(item: GreasySized[Self]) -> bool:
                    return (
                        item.get_value().name == mask_layer.name
                        and item.get_value().object_index == self.object_index
                    )

                index = find_index(greasy_layers, find_layer_mask)
                if index < 0:
                    index = 0
                self.masks.append(
                    GreasySized(GreasyLayerMask(index, mask_layer.invert))
                )

    def encode_data(self) -> bytes:
        return (
            self.name.encode_data()
            + self.object_index.encode_data()
            + self.blend_mode.encode_data()
            + self.flags.encode_data()
            + self.opacity.encode_data()
            + self.translation.encode_data()
            + self.rotation_euler.encode_data()
            + self.scale.encode_data()
            + self.tint_color.encode_data()
            + self.tint_factor.encode_data()
            + self.radius_offset.encode_data()
            + self.masks.encode_data()
        )

    def get_byte_size(self) -> int:
        return (
            self.name.get_byte_size()
            + self.object_index.get_byte_size()
            + self.blend_mode.get_byte_size()
            + self.flags.get_byte_size()
            + self.opacity.get_byte_size()
            + self.translation.get_byte_size()
            + self.rotation_euler.get_byte_size()
            + self.scale.get_byte_size()
            + self.tint_color.get_byte_size()
            + self.tint_factor.get_byte_size()
            + self.radius_offset.get_byte_size()
            + self.masks.get_byte_size()
        )


class GreasyStrokeMaterialDefinition(GreasySized):
    def __init__(
        self,
        texture_buffer: GreasyOpaqueBuffer,
        textures: GreasyArray[GreasySized[GreasyTextureDefinition]],
        material: Material,
    ) -> None:
        assert material.grease_pencil is not None
        self.name = GreasyString(material.name)
        grease_pencil_material = material.grease_pencil
        self.alignment = GreasyU8(LINE_ALIGNMENT[grease_pencil_material.alignment_mode])
        self.placement = GreasyU8(LINE_PLACEMENT[grease_pencil_material.placement_mode])
        self.rotation = GreasyF32(grease_pencil_material.alignment_rotation)
        self.base_color = GreasyVec4(4, (grease_pencil_material.color[0], grease_pencil_material.color[1], grease_pencil_material.color[2], grease_pencil_material.color[3]))  # type: ignore
        self.line_style = GreasyU8(LINE_STYLE[grease_pencil_material.stroke_style])
        self.texture_index = GreasyU32(0)
        if (
            grease_pencil_material.stroke_style == "TEXTURE"
            and grease_pencil_material.stroke_image is not None
        ):
            found_texture = False
            for i, t in enumerate(textures):
                if (
                    grease_pencil_material.stroke_image is not None
                    and grease_pencil_material.stroke_image.name == t.get_value().name
                ):
                    found_texture = True
                    self.texture_index = GreasyU32(i)
                    break
            if not found_texture:
                self.texture_index = GreasyU32(len(textures))
                textures.append(
                    GreasySized(
                        GreasyTextureDefinition(
                            texture_buffer, grease_pencil_material.stroke_image
                        )
                    )
                )
        self.line_type = GreasyU8(LINE_TYPE[grease_pencil_material.mode])
        self.flags = GreasyU8Flags()
        self.flags[0] = grease_pencil_material.use_stroke_holdout
        self.flags[1] = grease_pencil_material.use_overlap_strokes
        self.placement_parameter = GreasyF32(0)
        if grease_pencil_material.placement_mode == "COUNT":
            self.placement_parameter = GreasyF32(grease_pencil_material.placement_count)
        elif grease_pencil_material.placement_mode == "DENSITY":
            self.placement_parameter = GreasyF32(
                grease_pencil_material.placement_density
            )
        elif grease_pencil_material.placement_mode == "RADIUS":
            self.placement_parameter = GreasyF32(
                grease_pencil_material.placement_radius_spacing
            )
        self.randomize_size = GreasyF32(0)
        self.randomize_strength = GreasyF32(0)
        self.randomize_rotation = GreasyF32(0)
        self.randomize_color_hue = GreasyF32(0)
        self.randomize_color_saturation = GreasyF32(0)
        self.randomize_color_value = GreasyF32(0)
        self.noise_scale = GreasyF32(0)
        self.noise_seed = GreasyI32(0)
        if grease_pencil_material.use_randomization:
            self.randomize_size = GreasyF32(grease_pencil_material.random_size_factor)
            self.randomize_strength = GreasyF32(
                grease_pencil_material.random_strength_factor
            )
            self.randomize_rotation = GreasyF32(
                grease_pencil_material.random_rotation_factor
            )
            self.randomize_color_hue = GreasyF32(
                grease_pencil_material.random_hue_factor
            )
            self.randomize_color_saturation = GreasyF32(
                grease_pencil_material.random_rotation_factor
            )
            self.randomize_color_value = GreasyF32(
                grease_pencil_material.random_value_factor
            )
            self.noise_scale = GreasyF32(grease_pencil_material.random_noise_scale)
            self.noise_seed = GreasyI32(grease_pencil_material.random_noise_seed)

    def encode_data(self) -> bytes:
        return (
            self.name.encode_data()
            + self.line_type.encode_data()
            + self.line_style.encode_data()
            + self.placement.encode_data()
            + self.alignment.encode_data()
            + self.flags.encode_data()
            + self.base_color.encode_data()
            + self.placement_parameter.encode_data()
            + self.rotation.encode_data()
            + self.randomize_size.encode_data()
            + self.randomize_strength.encode_data()
            + self.randomize_rotation.encode_data()
            + self.randomize_color_hue.encode_data()
            + self.randomize_color_saturation.encode_data()
            + self.randomize_color_value.encode_data()
            + self.noise_scale.encode_data()
            + self.noise_seed.encode_data()
            + self.texture_index.encode_data()
        )

    def get_byte_size(self) -> int:
        return (
            self.name.get_byte_size()
            + self.line_type.get_byte_size()
            + self.line_style.get_byte_size()
            + self.placement.get_byte_size()
            + self.alignment.get_byte_size()
            + self.flags.get_byte_size()
            + self.base_color.get_byte_size()
            + self.placement_parameter.get_byte_size()
            + self.rotation.get_byte_size()
            + self.randomize_size.get_byte_size()
            + self.randomize_strength.get_byte_size()
            + self.randomize_rotation.get_byte_size()
            + self.randomize_color_hue.get_byte_size()
            + self.randomize_color_saturation.get_byte_size()
            + self.randomize_color_value.get_byte_size()
            + self.noise_scale.get_byte_size()
            + self.noise_seed.get_byte_size()
            + self.texture_index.get_byte_size()
        )


X = TypeVar("X")


def find_index(lst: GreasyArray[TSizable], matches: Callable[[TSizable], bool]) -> int:
    for i, l in enumerate(lst):
        if matches(l):
            return i
    return -1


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
        super().__init__()
        self.layer_index = GreasyU32(layer_index)
        self.stroke_count = GreasyU32(stroke_count)
        self.stroke_point_count = GreasyU32(stroke_point_count)
        self.mesh_count = GreasyU32(mesh_count)
        self.mesh_triangle_count = GreasyU32(mesh_triangle_count)
        self.mesh_point_count = GreasyU32(mesh_point_count)

    def encode_data(self) -> bytes:
        return (
            self.layer_index.encode_data()
            + self.stroke_count.encode_data()
            + self.stroke_point_count.encode_data()
            + self.mesh_count.encode_data()
            + self.mesh_triangle_count.encode_data()
            + self.mesh_point_count.encode_data()
        )

    def get_byte_size(self) -> int:
        return (
            self.layer_index.get_byte_size()
            + self.stroke_count.get_byte_size()
            + self.stroke_point_count.get_byte_size()
            + self.mesh_count.get_byte_size()
            + self.mesh_triangle_count.get_byte_size()
            + self.mesh_point_count.get_byte_size()
        )


class GreasyFrame(GreasySizable):
    def __init__(self, frame_number: int) -> None:
        self.frame_number = GreasyU32(frame_number)
        self.layers: GreasyArray[GreasySized[GreasyFrameLayer]] = GreasyArray()
        self.buffers = GreasyBuffers()
        self.current_mesh_index = 0
        self.current_mesh_triangle_index = 0
        self.current_mesh_point_index = 0
        self.current_stroke_index = 0
        self.current_stroke_point_index = 0

    def get_byte_size(self) -> int:
        return (
            self.frame_number.get_byte_size()
            + self.layers.get_byte_size()
            + self.buffers.get_byte_size()
        )

    def add_mesh_layer(
        self,
        context: Context,
        obj: Object,
        layer_index: int,
        stroke_materials: GreasyArray[GreasySized[GreasyStrokeMaterialDefinition]],
        mesh_materials: GreasyArray[GreasySized[GreasyMeshMaterialDefinition]],
        greasy_layers: GreasyArray[GreasySized[GreasyLayerDefinition]],
    ):
        pass

    def add_grease_pencil_layer(
        self,
        context: Context,
        obj: Object,
        layer_index: int,
        layer: GreasePencilLayer,
        frame: GreasePencilFrame,
        stroke_materials: GreasyArray[GreasySized[GreasyStrokeMaterialDefinition]],
        mesh_materials: GreasyArray[GreasySized[GreasyMeshMaterialDefinition]],
        greasy_layers: GreasyArray[GreasySized[GreasyLayerDefinition]],
    ) -> None:
        assert obj is not None
        stroke_count = 0
        stroke_point_count = 0
        mesh_count = 0
        mesh_triangle_count = 0
        mesh_point_count = 0
        temp_obj = None
        try:
            geo, temp_obj = get_evaluated_geometry(
                frame.frame_number, obj, layer_index, context
            )
            pointcloud = geo.instances_pointcloud()
            if pointcloud is None or len(pointcloud.points) == 0:
                return
            index_attribute: Attribute = pointcloud.attributes[".reference_index"]
            assert index_attribute is not None
            index_data: bpy_prop_collection[tuple[int, IntAttributeValue]] = index_attribute.data  # type: ignore
            assert index_data is not None
            assert isinstance(index_data, bpy_prop_collection)
            index_items: list[tuple[int, IntAttributeValue]] = index_data.items()  # type: ignore
            assert len(index_items) == 2
            strokes_index = index_items[0][1].value
            fills_index = index_items[1][1].value
            stroke_fill_references: list[GeometrySet] = geo.instance_references()  # type: ignore
            assert stroke_fill_references is not None
            strokes = stroke_fill_references[strokes_index].curves
            stroke_count = 0
            if strokes is not None:
                stroke_count = len(strokes.curves)
                stroke_attributes = strokes.attributes
                for s in strokes.curves:
                    point_start_index = self.current_stroke_point_index
                    curve_type = CURVE_TYPE["POLY"]
                    cyclic = False
                    material_index = 0
                    softness = 0
                    start_cap = False
                    end_cap = False
                    init_time = 0
                    aspect_ratio = 1
                    u_scale = 1
                    tint_color = (1, 1, 1, 1)
                    if "curve_type" in stroke_attributes:
                        curve_type_attribute = stroke_attributes["curve_type"]
                        curve_type = curve_type_attribute.data.items()[s.index][1].value  # type: ignore
                    if "cyclic" in stroke_attributes:
                        cyclic_attribute = stroke_attributes["cyclic"]
                        cyclic = cyclic_attribute.data.items()[s.index][1].value  # type: ignore
                    if "material_index" in stroke_attributes:
                        material_index_attribute = stroke_attributes["material_index"]
                        material_index = material_index_attribute.data.items()[s.index][1].value  # type: ignore
                    if "softness" in stroke_attributes:
                        softness_attribute = stroke_attributes["softness"]
                        softness = softness_attribute.data.items()[s.index][1].value  # type: ignore
                    if "start_cap" in stroke_attributes:
                        start_cap_attribute = stroke_attributes["start_cap"]
                        start_cap = 0 == material_index_attribute.data.items()[s.index][1].value  # type: ignore
                    if "end_cap" in stroke_attributes:
                        end_cap_attribute = stroke_attributes["end_cap"]
                        end_cap = 0 == end_cap_attribute.data.items()[s.index][1].value  # type: ignore
                    if "aspect_ratio" in stroke_attributes:
                        aspect_ratio_attribute = stroke_attributes["aspect_ratio"]
                        aspect_ratio = aspect_ratio_attribute.data.items()[s.index][1].value  # type: ignore
                    if "init_time" in stroke_attributes:
                        init_time_attribute = stroke_attributes["init_time"]
                        init_time = init_time_attribute.data.items()[s.index][1].value  # type: ignore
                    if "tint_color" in stroke_attributes:
                        tint_color_attribute = stroke_attributes["tint_color"]
                        tint_color = tint_color_attribute.data.items()[s.index][1].color  # type: ignore
                    if "u_scale" in stroke_attributes:
                        u_scale_attribute = stroke_attributes["u_scale"]
                        u_scale = u_scale_attribute.data.items()[s.index][1].value  # type: ignore

                    for p in s.points:
                        opacity = 1
                        rotation = 0
                        radius = 0
                        factor = 0
                        rotation = 0
                        old_index = p.index
                        vertex_color = (1, 1, 1, 1)
                        length = 0
                        if "opacity" in stroke_attributes:
                            opacity_attribute = stroke_attributes["opacity"]
                            opacity = opacity_attribute.data.items()[p.index][1].value  # type: ignore
                        if "radius" in stroke_attributes:
                            radius_attribute = stroke_attributes["radius"]
                            radius = radius_attribute.data.items()[p.index][1].value  # type: ignore
                        if "old_index" in stroke_attributes:
                            old_index_attribute = stroke_attributes["old_index"]
                            old_index = old_index_attribute.data.items()[p.index][1].value  # type: ignore
                        if "rotation" in stroke_attributes:
                            rotation_attribute = stroke_attributes["rotation"]
                            rotation = rotation_attribute.data.items()[p.index][1].value  # type: ignore
                        if "factor" in stroke_attributes:
                            factor_attribute = stroke_attributes["factor"]
                            factor = factor_attribute.data.items()[p.index][1].value  # type: ignore
                        if "length" in stroke_attributes:
                            length_attribute = stroke_attributes["length"]
                            length = length_attribute.data.items()[p.index][1].value  # type: ignore
                        if "vertex_color" in stroke_attributes:
                            vertex_color_attribute = stroke_attributes["vertex_color"]
                            vertex_color = vertex_color_attribute.data.items()[p.index][1].color  # type: ignore
                        greasy_point_attributes = GreasyStrokePointAttributes(
                            opacity,
                            rotation,
                            radius,
                            factor,
                            length,
                            old_index,
                            vertex_color,
                        )
                        self.buffers.stroke_point_attributes.append(
                            greasy_point_attributes
                        )
                        if curve_type != CURVE_TYPE["POLY"]:
                            # If not POLY, add control points
                            self.current_stroke_point_index += 3
                            left_tangent = (
                                p.position[0],
                                p.position[1],
                                p.position[2],
                                0,
                            )
                            right_tangent = (
                                p.position[0],
                                p.position[1],
                                p.position[2],
                                0,
                            )
                            if "left_tangent" in stroke_attributes:
                                left_tangent_attribute = stroke_attributes[
                                    "left_tangent"
                                ]
                                left_tangent = left_tangent_attribute.data.items()[p.index][1].vector  # type: ignore
                                left_tangent = (
                                    left_tangent[0],
                                    left_tangent[1],
                                    left_tangent[2],
                                    0,
                                )
                            if "right_tangent" in stroke_attributes:
                                right_tangent_attribute = stroke_attributes[
                                    "right_tangent"
                                ]
                                right_tangent = right_tangent_attribute.data.items()[p.index][1].vector  # type: ignore
                                right_tangent = (
                                    right_tangent[0],
                                    right_tangent[1],
                                    right_tangent[2],
                                    0,
                                )
                            self.buffers.stroke_positions.append(
                                GreasyVec4(4, left_tangent)
                            )
                            self.buffers.stroke_positions.append(
                                GreasyVec4(
                                    4, (p.position[0], p.position[1], p.position[2], 0)
                                )
                            )
                            self.buffers.stroke_positions.append(
                                GreasyVec4(4, right_tangent)
                            )
                        else:
                            self.current_stroke_point_index += 1
                            # TODO: Add curve tangents to positions
                            self.buffers.stroke_positions.append(
                                GreasyVec4(
                                    4, (p.position[0], p.position[1], p.position[2], 0)
                                )
                            )
                    self.buffers.strokes.append(
                        GreasyStrokeAttributes(
                            curve_type,
                            start_cap,
                            end_cap,
                            cyclic,
                            softness,
                            u_scale,
                            aspect_ratio,
                            init_time,
                            material_index,
                            point_start_index,
                            self.current_stroke_point_index - point_start_index,
                        )
                    )
                    self.current_stroke_index += 1
            fills = stroke_fill_references[fills_index]
            fills_pointcloud = fills.instances_pointcloud()
            fills_references = fills.instance_references()
            mesh_count = 0
            mesh_triangle_count = 0
            mesh_point_count = 0
            if fills_pointcloud is not None and len(fills_pointcloud.points) > 0:
                mesh_count = len(fills_pointcloud.points)
                fills_index_attribute: Attribute = fills_pointcloud.attributes[
                    ".reference_index"
                ]
                assert fills_index_attribute is not None
                fills_index_data: bpy_prop_collection[tuple[int, IntAttributeValue]] = fills_index_attribute.data  # type: ignore
                assert fills_index_data is not None
                assert isinstance(fills_index_data, bpy_prop_collection)
                fills_index_items: list[tuple[int, IntAttributeValue]] = fills_index_data.items()  # type: ignore
                for fill_index, _ in fills_index_items:
                    fill_mesh_and_spline = fills_references[fill_index]
                    assert fill_mesh_and_spline is not None
                    assert isinstance(fill_mesh_and_spline, GeometrySet)
                    fill_mesh = fill_mesh_and_spline.mesh
                    fill_spline = fill_mesh_and_spline.curves
                    assert fill_mesh is not None
                    assert fill_spline is not None

                    uv_map_attribute = fill_mesh.attributes["UVMap"]
                    material_index: int = fill_spline.attributes["material_index"].data.items()[0][0]  # type: ignore
                    fill_opacity = 1.0
                    fill_color = (1, 1, 1, 1)
                    uv_translation = (0, 0)
                    uv_scale = (1, 1)
                    uv_rotation = 0.0
                    point_start_index = self.current_mesh_point_index
                    triangle_start_index = self.current_mesh_triangle_index
                    triangle_count = 0
                    stroke_time = 0
                    if "fill_opacity" in fill_spline.attributes:
                        fill_opacity = fill_spline.attributes["fill_opacity"].data.items()[0][1].value  # type: ignore
                    if "uv_translation" in fill_spline.attributes:
                        uv_translation = fill_spline.attributes["uv_translation"].data.items()[0][1].vector  # type: ignore
                    if "uv_scale" in fill_spline.attributes:
                        uv_scale = fill_spline.attributes["uv_scale"].data.items()[0][1].vector  # type: ignore
                    if "fill_color" in fill_spline.attributes:
                        fill_color = fill_spline.attributes["fill_color"].data.items()[0][1].color  # type: ignore
                    if "uv_rotation" in fill_spline.attributes:
                        uv_rotation = fill_spline.attributes["uv_rotation"].data.items()[0][1].value  # type: ignore
                    if "init_time" in fill_spline.attributes:
                        stroke_time = fill_spline.attributes["init_time"].data.items()[0][1].value  # type: ignore
                    for v in fill_mesh.vertices:
                        index = v.index
                        normal = v.normal
                        position = v.co
                        uv_position = uv_map_attribute.data.items()[index][1].vector  # type: ignore
                        vertex_attrs = GreasyMeshVertexAttributes(
                            uv_position, (normal[0], normal[1], normal[2])
                        )
                        self.buffers.mesh_vertex_attributes.append(vertex_attrs)
                        self.buffers.mesh_vertex_positions.append(
                            GreasyVec4(4, (position[0], position[1], position[2], 0))
                        )
                        self.current_mesh_point_index += 1
                    fill_bmesh = bmesh.new()
                    try:
                        fill_bmesh.from_mesh(fill_mesh)
                        fill_bmesh.faces.ensure_lookup_table()
                        for f in fill_bmesh.faces:
                            for v in f.verts:
                                self.buffers.mesh_triangle_indices.append(
                                    GreasyU32(v.index + point_start_index)
                                )
                            self.current_mesh_triangle_index += 1
                        self.current_mesh_index += 1
                    finally:
                        fill_bmesh.free()

                    material = fill_mesh.materials[material_index]

                    def matches_material(
                        item: GreasySized[GreasyMeshMaterialDefinition],
                    ) -> bool:
                        if material == None:
                            return False
                        return item.get_value().name.value == material.name

                    material_index = max(
                        find_index(mesh_materials, matches_material), 0
                    )
                    self.buffers.meshes.append(
                        GreasyMeshAttributes(
                            uv_translation,
                            uv_scale,
                            uv_rotation,
                            stroke_time,
                            fill_color,
                            fill_opacity,
                            material_index,
                            triangle_start_index,
                            triangle_count,
                        )
                    )

            self.layers.append(
                GreasySized(
                    GreasyFrameLayer(
                        layer_index,
                        stroke_count,
                        stroke_point_count,
                        mesh_count,
                        mesh_triangle_count,
                        mesh_point_count,
                    )
                )
            )
            # TODO: Add layer data to buffers
        finally:
            if temp_obj != None:
                bpy.data.objects.remove(temp_obj)
        self.layers.append(
            GreasySized(
                GreasyFrameLayer(
                    layer_index,
                    stroke_count,
                    stroke_point_count,
                    mesh_count,
                    mesh_triangle_count,
                    mesh_point_count,
                )
            )
        )

    def encode_data(self) -> bytes:
        return (
            self.frame_number.encode_data()
            + self.layers.encode_data()
            + self.buffers.encode_data()
        )


class GreasyStrokeAttributes(GreasySizable):
    def __init__(
        self,
        curve_type: int,
        start_cap: bool,
        end_cap: bool,
        cyclic: bool,
        softness: float,
        u_scale: float,
        aspect_ratio: float,
        stroke_time: float,
        material_index: int,
        point_start_index: int,
        point_count: int,
    ) -> None:
        super().__init__()
        self.curve_type = GreasyU8(curve_type)
        self.flags = GreasyU8Flags()
        self.flags[0] = start_cap
        self.flags[1] = end_cap
        self.flags[2] = cyclic
        self.softness = GreasyF32(softness)
        self.stroke_time = GreasyF32(stroke_time)
        self.u_scale = GreasyF16(u_scale)
        self.aspect_ratio = GreasyF16(aspect_ratio)
        self.material_index = GreasyU32(material_index)
        self.point_start_index = GreasyU32(point_start_index)
        self.point_count = GreasyU32(point_count)

    def get_byte_size(self) -> int:
        return (
            self.curve_type.get_byte_size()
            + self.flags.get_byte_size()
            + self.softness.get_byte_size()
            + self.u_scale.get_byte_size()
            + self.aspect_ratio.get_byte_size()
            + self.stroke_time.get_byte_size()
            + self.material_index.get_byte_size()
            + self.point_start_index.get_byte_size()
            + self.point_count.get_byte_size()
        )

    def encode_data(self) -> bytes:
        return (
            self.curve_type.encode_data()
            + self.flags.encode_data()
            + self.softness.encode_data()
            + self.u_scale.encode_data()
            + self.aspect_ratio.encode_data()
            + self.stroke_time.encode_data()
            + self.material_index.encode_data()
            + self.point_start_index.encode_data()
            + self.point_count.encode_data()
        )


class GreasyStrokePointAttributes(GreasySizable):
    def __init__(
        self,
        opacity: float,
        rotation: float,
        radius: float,
        factor: float,
        length: float,
        source_point_index: int,
        vertex_color: tuple[float, float, float, float],
    ) -> None:
        super().__init__()
        self.opacity = GreasyF16(opacity)
        self.rotation = GreasyF16(rotation)
        self.radius = GreasyF16(radius)
        self.factor = GreasyF16(factor)
        self.length = GreasyF16(length)
        self.source_point_index = GreasyU32(source_point_index)
        self.vertex_color = GreasyByteColor(vertex_color)

    def get_byte_size(self) -> int:
        return (
            self.opacity.get_byte_size()
            + self.rotation.get_byte_size()
            + self.radius.get_byte_size()
            + self.factor.get_byte_size()
            + self.length.get_byte_size()
            + self.source_point_index.get_byte_size()
            + self.vertex_color.get_byte_size()
        )

    def encode_data(self) -> bytes:
        return (
            self.opacity.encode_data()
            + self.rotation.encode_data()
            + self.radius.encode_data()
            + self.factor.encode_data()
            + self.length.encode_data()
            + self.source_point_index.encode_data()
            + self.vertex_color.encode_data()
        )


class GreasyMeshAttributes(GreasySizable):
    def __init__(
        self,
        uv_translation: tuple[float, float],
        uv_scale: tuple[float, float],
        uv_rotation: float,
        stroke_time: float,
        fill_color: tuple[float, float, float, float],
        fill_opacity: float,
        material_index: int,
        triangle_start_index: int,
        triangle_count: int,
    ) -> None:
        super().__init__()
        self.uv_translation = GreasyVec2(2, uv_translation)
        self.uv_scale = GreasyVec2(2, uv_scale)
        self.stroke_time = GreasyF16(stroke_time)
        self.uv_rotation = GreasyF16(uv_rotation)
        self.fill_color = GreasyByteColor(fill_color)
        self.fill_opacity = GreasyF32(fill_opacity)
        self.material_index = GreasyU32(material_index)
        self.start_index = GreasyU32(triangle_start_index)
        self.triangle_count = GreasyU32(triangle_count)

    def get_byte_size(self) -> int:
        return (
            self.uv_translation.get_byte_size()
            + self.uv_scale.get_byte_size()
            + self.uv_rotation.get_byte_size()
            + self.stroke_time.get_byte_size()
            + self.fill_color.get_byte_size()
            + self.fill_opacity.get_byte_size()
            + self.material_index.get_byte_size()
            + self.start_index.get_byte_size()
            + self.triangle_count.get_byte_size()
        )

    def encode_data(self) -> bytes:
        return (
            self.uv_translation.encode_data()
            + self.uv_scale.encode_data()
            + self.uv_rotation.encode_data()
            + self.stroke_time.encode_data()
            + self.fill_color.encode_data()
            + self.fill_opacity.encode_data()
            + self.material_index.encode_data()
            + self.start_index.encode_data()
            + self.triangle_count.encode_data()
        )


class GreasyMeshVertexAttributes(GreasySizable):
    def __init__(
        self, uv_position: tuple[float, float], normal: tuple[float, float, float]
    ) -> None:
        super().__init__()
        self.uv_position = GreasyVec2(4, uv_position)
        self.normal = GreasyVec2(4, (normal[0], normal[1]))

    def get_byte_size(self) -> int:
        return self.uv_position.get_byte_size() + self.normal.get_byte_size()

    def encode_data(self) -> bytes:
        return self.uv_position.encode_data() + self.normal.encode_data()


class GreasyObjectDefinition(GreasySized):
    def __init__(
        self,
        context: Context,
        obj: Object,
        data: GreasePencil,
        texture_data: GreasyOpaqueBuffer,
        textures: GreasyArray[GreasySized[GreasyTextureDefinition]],
        gradients: GreasyArray[GreasySized[GreasyGradient]],
        stroke_materials: GreasyArray[GreasySized[GreasyStrokeMaterialDefinition]],
        mesh_materials: GreasyArray[GreasySized[GreasyMeshMaterialDefinition]],
        greasy_objects: GreasyArray[GreasySized[Self]],
        greasy_layers: GreasyArray[GreasySized[GreasyLayerDefinition]],
        greasy_frames: GreasyArray[GreasySized[GreasyFrame]],
        frame_range: tuple[int, int],
    ) -> None:
        # Add materials
        for material_slot in obj.material_slots:
            if material_slot.material is None:
                continue
            mat = material_slot.material
            mesh_material: GreasyMeshMaterialDefinition | None = None
            for m in mesh_materials:
                assert isinstance(m, GreasySized)
                assert isinstance(m.get_value(), GreasyMeshMaterialDefinition)
                if m.get_value().name.value == mat.name:
                    mesh_material = m.get_value()
                    break
            if mesh_material == None:
                mesh_materials.append(
                    GreasySized(
                        GreasyMeshMaterialDefinition(
                            gradients, texture_data, textures, mat
                        )
                    )
                )
            stroke_material: GreasyStrokeMaterialDefinition | None = None
            for m in stroke_materials:
                if m.get_value().name.value == mat.name:
                    stroke_material = m.get_value()
                    break
            if stroke_material == None:
                stroke_materials.append(
                    GreasySized(
                        GreasyStrokeMaterialDefinition(texture_data, textures, mat)
                    )
                )
        self.object_index = len(greasy_objects)
        self.name = GreasyString(obj.name)
        self.flags = GreasyU8Flags()
        self.flags[0] = obj.use_grease_pencil_lights
        if data.stroke_depth_order == "2D":
            self.stroke_depth_order = GreasyU8(STROKE_DEPTH_ORDER["ORDER_2D_LAYERS"])
        elif data.stroke_depth_order == "3D":
            self.stroke_depth_order = GreasyU8(STROKE_DEPTH_ORDER["ORDER_3D_LOCATION"])
        for layer in data.layers:
            greasy_layers.append(
                GreasySized(
                    GreasyLayerDefinition(
                        layer.name, layer, self.object_index, greasy_layers
                    )
                )
            )
        self.build_frames(
            context,
            obj,
            data,
            texture_data,
            textures,
            gradients,
            stroke_materials,
            mesh_materials,
            greasy_objects,
            greasy_layers,
            greasy_frames,
            frame_range,
        )

    def build_frames(
        self,
        context: Context,
        obj: Object,
        data: GreasePencil,
        texture_data: GreasyOpaqueBuffer,
        textures: GreasyArray[GreasySized[GreasyTextureDefinition]],
        gradients: GreasyArray[GreasySized[GreasyGradient]],
        stroke_materials: GreasyArray[GreasySized[GreasyStrokeMaterialDefinition]],
        mesh_materials: GreasyArray[GreasySized[GreasyMeshMaterialDefinition]],
        greasy_objects: GreasyArray[GreasySized[Self]],
        greasy_layers: GreasyArray[GreasySized[GreasyLayerDefinition]],
        greasy_frames: GreasyArray[GreasySized[GreasyFrame]],
        frame_range: tuple[int, int],
    ):
        for layer in data.layers:

            def find_layer_index(item: GreasySized[GreasyLayerDefinition]) -> bool:
                v = item.get_value()
                return (
                    v.object_index.value == self.object_index
                    and v.name.value == layer.name
                )

            layer_index = find_index(greasy_layers, find_layer_index)
            assert layer_index >= 0

            frames = layer.frames
            if frames == None or len(frames) == 0:
                continue
            next_frame = 0
            layer_frame_index = 0
            while next_frame < len(greasy_frames) and layer_frame_index < len(
                layer.frames
            ):
                current_greasy_frame = greasy_frames[next_frame]
                current_greasy_frame_number = (
                    current_greasy_frame.get_value().frame_number.value
                )
                current_frame = frames[layer_frame_index]
                current_frame_number = current_frame.frame_number
                if current_frame_number > frame_range[1]:
                    break
                current_frame_number = current_frame.frame_number - frame_range[0]
                if current_frame_number == current_greasy_frame_number:
                    current_greasy_frame.get_value().add_grease_pencil_layer(
                        context,
                        obj,
                        layer_index,
                        layer,
                        current_frame,
                        stroke_materials,
                        mesh_materials,
                        greasy_layers,
                    )
                    next_frame = next_frame + 1
                layer_frame_index = layer_frame_index + 1

    def encode_data(self) -> bytes:
        return (
            self.name.encode_data()
            + self.flags.encode_data()
            + self.stroke_depth_order.encode_data()
        )

    def get_byte_size(self) -> int:
        return (
            self.name.get_byte_size()
            + self.flags.get_byte_size()
            + self.stroke_depth_order.get_byte_size()
        )


class GreasyBufferStrides(GreasySizable):
    def __init__(self) -> None:
        self.strokes = GreasyU32(20)
        self.stroke_positions = GreasyU32(16)
        self.stroke_point_attributes = GreasyU32(20)
        self.meshes = GreasyU32(32)
        self.mesh_triangle_indices = GreasyU32(4)
        self.mesh_vertex_positions = GreasyU32(16)
        self.mesh_vertex_attributes = GreasyU32(16)

    def encode_data(self) -> bytes:
        return (
            self.strokes.encode_data()
            + self.stroke_positions.encode_data()
            + self.stroke_point_attributes.encode_data()
            + self.meshes.encode_data()
            + self.mesh_triangle_indices.encode_data()
            + self.mesh_vertex_positions.encode_data()
            + self.mesh_vertex_attributes.encode_data()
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


class GreasyFrontmatter(GreasySizable):
    def __init__(
        self,
        context: Context,
        collection: Collection,
        frame_range: tuple[int, int],
        texture_data: GreasyOpaqueBuffer,
        frames: GreasyArray[GreasySized[GreasyFrame]],
    ) -> None:
        self.frame_time = GreasyF32(
            1.0 / (context.scene.render.fps / context.scene.render.fps_base)
        )
        self.gradients: GreasyArray[GreasySized[GreasyGradient]] = GreasyArray()
        self.textures: GreasyArray[GreasySized[GreasyTextureDefinition]] = GreasyArray()
        self.mesh_materials: GreasyArray[GreasySized[GreasyMeshMaterialDefinition]] = (
            GreasyArray()
        )
        self.stroke_materials: GreasyArray[
            GreasySized[GreasyStrokeMaterialDefinition]
        ] = GreasyArray()
        self.objects: GreasyArray[GreasySized[GreasyObjectDefinition]] = GreasyArray()
        self.layers: GreasyArray[GreasySized[GreasyLayerDefinition]] = GreasyArray()
        self.buffer_strides = GreasySized(GreasyBufferStrides())

        for obj in collection.all_objects:
            assert obj is not None
            if obj.type != "GREASEPENCIL":
                continue
            assert isinstance(obj.data, GreasePencil)
            greasy_object = GreasyObjectDefinition(
                context,
                obj,
                obj.data,
                texture_data,
                self.textures,
                self.gradients,
                self.stroke_materials,
                self.mesh_materials,
                self.objects,
                self.layers,
                frames,
                frame_range,
            )
            self.objects.append(GreasySized(greasy_object))

    def encode_data(self) -> bytes:
        return (
            self.frame_time.encode_data()
            + self.gradients.encode_data()
            + self.textures.encode_data()
            + self.mesh_materials.encode_data()
            + self.stroke_materials.encode_data()
            + self.objects.encode_data()
            + self.layers.encode_data()
            + self.buffer_strides.encode_data()
        )

    def get_byte_size(self) -> int:
        return (
            self.frame_time.get_byte_size()
            + self.gradients.get_byte_size()
            + self.textures.get_byte_size()
            + self.mesh_materials.get_byte_size()
            + self.stroke_materials.get_byte_size()
            + self.objects.get_byte_size()
            + self.layers.get_byte_size()
            + self.buffer_strides.get_byte_size()
        )


class GreasyFile(GreasyEncodable):
    def __init__(
        self,
        collection: Collection,
        frame_range: tuple[int, int],
        context: Context,
    ):
        self.frames: GreasyArray[GreasySized[GreasyFrame]] = GreasyArray()
        frames: set[int] = set()
        # Always add frame 0
        frames.add(0)
        for o in collection.all_objects:
            if o is None:
                continue
            if o.type != "GREASEPENCIL":
                continue
            assert isinstance(o.data, GreasePencil)
            grease_pencil = o.data
            for l in grease_pencil.layers:
                for f in l.frames:
                    if f.frame_number < frame_range[0]:
                        continue
                    if f.frame_number > frame_range[1]:
                        break
                    frame_number = f.frame_number - frame_range[0]
                    frames.add(frame_number)
        for f in sorted(frames):
            self.frames.append(GreasySized(GreasyFrame(f)))
        self.texture_data = GreasyOpaqueBuffer()
        self.frontmatter = GreasySized(
            GreasyFrontmatter(
                context, collection, frame_range, self.texture_data, self.frames
            )
        )

    def encode_data(self) -> bytes:
        # Magic string and version header
        return (
            b"GREASY"
            # Major version
            + GreasyU16(0).encode_data()
            + self.frontmatter.encode_data()
            + self.texture_data.encode_data()
            + self.frames.encode_data()
        )
