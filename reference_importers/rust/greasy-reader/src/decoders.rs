use std::io::Read;
use std::vec::Vec;
#[cfg(feature = "serde")]
use serde::Serialize;

#[derive(Debug)]
pub enum Error {
    Io(std::io::Error),
    MalformedHeader,
    MalformedFrontmatter,
    UnsupportedVersion { major_version: i32 },
    UnexpectedEof,
    LargerThanExpectedTextureBufferSize,
    MalformedString,
    EnumValueOutOfRange(u8),
}

macro_rules! enum_u8 {
    (pub enum $name:ident {
        $($k:ident = $v:literal,)*
    }) => (
        #[repr(u8)]
        #[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
        #[cfg_attr(feature = "serde", derive(Serialize))]
        pub enum $name {
            $($k = $v,)*
        }

        impl TryFrom<u8> for $name {
            type Error = Error;
            fn try_from(value: u8) -> Result<Self, Error> {
                match value {
                    $($v => Ok($name::$k),)*
                    v => Err(Error::EnumValueOutOfRange(v))
                }
            }
        }
    )
}

#[derive(Debug, Clone, Copy)]
#[cfg_attr(feature = "serde", derive(Serialize))]
pub struct Header {
    pub major_version: u32,
}

impl Decoder<Header> for Header {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<Header, Error> {
        let mut buf = [0u8; 6];
        reader.read_exact(&mut buf)?;
        if String::from_utf8_lossy(&buf) != "GREASY" {
            return Err(Error::MalformedHeader);
        }
        let mut major_version_bytes = [0u8; 2];
        reader.read_exact(&mut major_version_bytes)?;
        let major_version: u16 = u16::from_le_bytes(major_version_bytes);
        if major_version > 0 {
            return Err(Error::UnsupportedVersion {
                major_version: major_version.into(),
            });
        }
        Ok(Header {
            major_version: major_version as u32,
        })
    }
}

impl Decoder<u16> for u16 {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<u16, Error> {
        let mut bytes = [0u8; 2];
        reader.read_exact(&mut bytes)?;
        Ok(u16::from_le_bytes(bytes))
    }
}

impl Decoder<u32> for u32 {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<u32, Error> {
        let mut bytes = [0u8; 4];
        reader.read_exact(&mut bytes)?;
        Ok(u32::from_le_bytes(bytes))
    }
}

impl Decoder<f32> for f32 {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<f32, Error> {
        let mut bytes = [0u8; 4];
        reader.read_exact(&mut bytes)?;
        Ok(f32::from_le_bytes(bytes))
    }
}

#[derive(Debug, Clone, Copy, PartialEq, PartialOrd)]
#[cfg_attr(feature = "serde", derive(Serialize))]
pub struct Vec2F32 {
    pub x: f32,
    pub y: f32,
}

impl Decoder<Vec2F32> for Vec2F32 {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<Vec2F32, Error> {
        Ok(Vec2F32 {
            x: f32::try_read_value(reader)?,
            y: f32::try_read_value(reader)?,
        })
    }
}

#[derive(Debug, Clone, Copy, PartialEq, PartialOrd)]
#[cfg_attr(feature = "serde", derive(Serialize))]
pub struct Vec3F32 {
    pub x: f32,
    pub y: f32,
    pub z: f32,
}

impl Decoder<Vec3F32> for Vec3F32 {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<Vec3F32, Error> {
        Ok(Vec3F32 {
            x: f32::try_read_value(reader)?,
            y: f32::try_read_value(reader)?,
            z: f32::try_read_value(reader)?,
        })
    }
}

#[derive(Debug, Clone, Copy, PartialEq, PartialOrd)]
pub struct Vec4F32 {
    pub x: f32,
    pub y: f32,
    pub z: f32,
    pub w: f32,
}

impl Decoder<Vec4F32> for Vec4F32 {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<Vec4F32, Error> {
        Ok(Vec4F32 {
            x: f32::try_read_value(reader)?,
            y: f32::try_read_value(reader)?,
            z: f32::try_read_value(reader)?,
            w: f32::try_read_value(reader)?,
        })
    }
}

#[derive(Debug, Clone)]
pub struct GreasySized<Value: Decoder<Value>> {
    pub size: usize,
    pub value: Value,
}

impl<V: Decoder<V>> Decoder<GreasySized<V>> for GreasySized<V> {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<GreasySized<V>, Error> {
        let size: usize = u32::try_read_value(reader)? as usize;
        println!("SIZE {}", size);
        let mut sub_buffer = Vec::with_capacity(size);
        reader.read_exact(&mut sub_buffer)?;
        let value = V::try_read_value(&mut sub_buffer.as_slice())?;
        Ok(GreasySized { size, value })
    }
}

impl<V: Decoder<V>> Decoder<V> for GreasySized<V> {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<V, Error> {
        let result: GreasySized<V> = GreasySized::<V>::try_read_value(reader)?;
        Ok(result.value)
    }
}

impl<V: Decoder<V>> Decoder<Vec<V>> for Vec<V> {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<Vec<V>, Error> {
        let count: usize = u32::try_read_value(reader)? as usize;
        let mut values = Vec::with_capacity(count);
        for _ in 0..count {
            values.push(V::try_read_value(reader)?);
        }
        Ok(values)
    }
}

impl<V: Decoder<V>> Decoder<Vec<V>> for Vec<GreasySized<V>> {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<Vec<V>, Error> {
        let count: usize = u32::try_read_value(reader)? as usize;
        let mut values = Vec::with_capacity(count);
        for _ in 0..count {
            values.push(GreasySized::try_read_value(reader)?);
        }
        Ok(values)
    }
}

impl Decoder<String> for String {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<String, Error> {
        let size: usize = u32::try_read_value(reader)? as usize;
        let mut buf = Vec::with_capacity(size);
        reader.read_exact(&mut buf)?;
        match String::from_utf8(buf) {
            Ok(str) => Ok(str),
            Err(_) => Err(Error::MalformedString),
        }
    }
}

#[derive(Debug, Clone, PartialEq)]
#[cfg_attr(feature = "serde", derive(Serialize))]
pub struct ColorF32 {
    pub r: f32,
    pub g: f32,
    pub b: f32,
    pub a: f32,
}

impl Decoder<ColorF32> for ColorF32 {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<ColorF32, Error> {
        Ok(ColorF32 {
            r: f32::try_read_value(reader)?,
            g: f32::try_read_value(reader)?,
            b: f32::try_read_value(reader)?,
            a: f32::try_read_value(reader)?,
        })
    }
}

pub struct ByteColor {
    pub r: u8,
    pub g: u8,
    pub b: u8,
    pub a: u8,
}

impl Decoder<u8> for u8 {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<u8, Error> {
        let mut buf = [0u8; 1];
        reader.read_exact(&mut buf)?;
        Ok(buf[0])
    }
}

impl Decoder<ByteColor> for ByteColor {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<ByteColor, Error> {
        Ok(ByteColor {
            r: u8::try_read_value(reader)?,
            g: u8::try_read_value(reader)?,
            b: u8::try_read_value(reader)?,
            a: u8::try_read_value(reader)?,
        })
    }
}

#[derive(Debug, Clone, PartialEq, PartialOrd, Eq)]
pub(crate) struct U8Bitfield(u8);

impl U8Bitfield {
    fn get(&self, i: u8) -> bool {
        self.0 & (1u8 << i) != 0
    }
}

impl Decoder<U8Bitfield> for U8Bitfield {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<U8Bitfield, Error> {
        Ok(U8Bitfield(u8::try_read_value(reader)?))
    }
}

impl From<U8Bitfield> for Vec<bool> {
    fn from(value: U8Bitfield) -> Self {
        Vec::from_fn(8, |i| value.0 >> i & 0b1 == 0b1)
    }
}

#[derive(Debug, Clone, PartialEq, PartialOrd)]
pub struct OpaqueBuffer(pub Vec<u8>);

impl Decoder<OpaqueBuffer> for OpaqueBuffer {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<OpaqueBuffer, Error> {
        let size: usize = u32::try_read_value(reader)? as usize;
        let mut result = Vec::with_capacity(size);
        reader.read_exact(&mut result)?;
        Ok(OpaqueBuffer(result))
    }
}

pub trait Decoder<Value> {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<Value, Error>;
}

impl From<std::io::Error> for Error {
    fn from(value: std::io::Error) -> Self {
        Error::Io(value)
    }
}

enum_u8! {
    pub enum GradientType {
        Linear = 0u8,
        Radial = 1u8,
    }
}

enum_u8! {
    pub enum GradientColorMode {
        Rgb = 0u8,
        Hsv = 1u8,
        Hsl = 2u8,
    }
}

enum_u8! {
    pub enum GradientInterpolation {
        Ease = 0u8,
        Cardinal = 1u8,
        Linear = 2u8,
        BSpline = 3u8,
        Constant = 4u8,
        Near = 5u8,
        Far = 6u8,
        Clockwise = 7u8,
        CounterClockwise = 8u8,
    }
}

#[derive(Debug, Clone, PartialEq)]
#[cfg_attr(feature = "serde", derive(Serialize))]
pub struct GradientStop {
    pub color: ColorF32,
    pub alpha: f32,
    pub position: f32,
}

impl Decoder<GradientStop> for GradientStop {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<GradientStop, Error> {
        Ok(GradientStop {
            color: ColorF32::try_read_value(reader)?,
            alpha: f32::try_read_value(reader)?,
            position: f32::try_read_value(reader)?,
        })
    }
}

#[derive(Debug, Clone, PartialEq)]
#[cfg_attr(feature = "serde", derive(Serialize))]
pub struct Gradient {
    pub gradient_type: GradientType,
    pub color_mode: GradientColorMode,
    pub interpolation: GradientInterpolation,
    pub stops: Vec<GradientStop>,
}

impl Decoder<Gradient> for Gradient {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<Gradient, Error> {
        Ok(Gradient {
            gradient_type: u8::try_read_value(reader)?.try_into()?,
            color_mode: u8::try_read_value(reader)?.try_into()?,
            interpolation: u8::try_read_value(reader)?.try_into()?,
            stops: Vec::<GreasySized<GradientStop>>::try_read_value(reader)?,
        })
    }
}

enum_u8! {
    pub enum TextureFormat {
        Jpeg = 0,
        OpenExr = 1,
        Png = 2,
        Webp = 3,
        Avif = 4,
        Bmp = 5,
        Targa = 6,
        TargaRaw = 7,
        Tiff = 8,
    }
}

#[derive(Debug, Clone, PartialEq)]
#[cfg_attr(feature = "serde", derive(Serialize))]
pub struct TextureDefinition {
    pub name: String,
    pub texture_format: TextureFormat,
    pub texture_size: usize,
}

impl Decoder<TextureDefinition> for TextureDefinition {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<TextureDefinition, Error> {
        Ok(TextureDefinition {
            name: String::try_read_value(reader)?,
            texture_format: u8::try_read_value(reader)?.try_into()?,
            texture_size: u32::try_read_value(reader)? as usize,
        })
    }
}

enum_u8! {
    pub enum FillStyle {
        Solid = 0u8,
        Gradient = 1u8,
        Texture = 2u8,
        Custom = 3u8,
    }
}

#[derive(Debug, Clone, Copy, PartialEq)]
#[cfg_attr(feature = "serde", derive(Serialize))]
pub struct MeshMaterialFlags {
    pub holdout: bool,
    pub clip_image: bool,
}

impl From<U8Bitfield> for MeshMaterialFlags {
    fn from(value: U8Bitfield) -> Self {
        MeshMaterialFlags {
            holdout: value.get(0),
            clip_image: value.get(1),
        }
    }
}

#[derive(Debug, Clone, PartialEq)]
#[cfg_attr(feature = "serde", derive(Serialize))]
pub struct MeshMaterial {
    pub name: String,
    pub fill_style: FillStyle,
    pub flags: MeshMaterialFlags,
    pub fill_index: u32,
    pub base_color: ColorF32,
    pub blend: f32,
    pub offset: Vec2F32,
    pub rotation: f32,
    pub scale: Vec2F32,
}

impl Decoder<MeshMaterial> for MeshMaterial {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<MeshMaterial, Error> {
        Ok(MeshMaterial {
            name: String::try_read_value(reader)?,
            fill_style: u8::try_read_value(reader)?.try_into()?,
            flags: U8Bitfield::try_read_value(reader)?.into(),
            fill_index: u32::try_read_value(reader)?,
            base_color: ColorF32::try_read_value(reader)?,
            blend: f32::try_read_value(reader)?,
            offset: Vec2F32::try_read_value(reader)?,
            rotation: f32::try_read_value(reader)?,
            scale: Vec2F32::try_read_value(reader)?,
        })
    }
}

#[derive(Debug, Clone, Copy, PartialEq)]
#[cfg_attr(feature = "serde", derive(Serialize))]
pub struct StrokeMaterialFlags {
    pub holdout: bool,
    pub self_overlap: bool,
}

impl From<U8Bitfield> for StrokeMaterialFlags {
    fn from(value: U8Bitfield) -> Self {
        StrokeMaterialFlags {
            holdout: value.get(0),
            self_overlap: value.get(1),
        }
    }
}

enum_u8! {
    pub enum LineType {
        Line = 0u8,
        Dots = 1u8,
        Squares = 2u8,
    }
}

enum_u8! {
    pub enum LineStyle {
        Solid = 0u8,
        Texture = 1u8,
    }
}

enum_u8! {
    pub enum LinePlacement {
        Count = 0u8,
        Radius = 1u8,
        Density = 2u8,
    }
}

enum_u8! {
    pub enum LineAlignment {
        Path = 0,
        Object = 1,
        Fixed = 2,
    }
}

#[derive(Debug, Clone, PartialEq)]
#[cfg_attr(feature = "serde", derive(Serialize))]
pub struct StrokeMaterial {
    pub name: String,
    pub line_type: LineType,
    pub line_style: LineStyle,
    pub placement: LinePlacement,
    pub alignment: LineAlignment,
    pub flags: StrokeMaterialFlags,
    pub base_color: ColorF32,
    pub placement_parameter: f32,
    pub rotation: f32,
    pub randomize_size: f32,
    pub randomize_strength: f32,
    pub randomize_rotation: f32,
    pub randomize_color_hue: f32,
    pub randomize_color_saturation: f32,
    pub randomize_color_value: f32,
    pub noise_scale: f32,
    pub texture_index: u32,
}

impl Decoder<StrokeMaterial> for StrokeMaterial {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<StrokeMaterial, Error> {
        Ok(StrokeMaterial {
            name: String::try_read_value(reader)?,
            line_type: u8::try_read_value(reader)?.try_into()?,
            line_style: u8::try_read_value(reader)?.try_into()?,
            placement: u8::try_read_value(reader)?.try_into()?,
            alignment: u8::try_read_value(reader)?.try_into()?,
            flags: U8Bitfield::try_read_value(reader)?.into(),
            base_color: ColorF32::try_read_value(reader)?,
            placement_parameter: f32::try_read_value(reader)?,
            rotation: f32::try_read_value(reader)?,
            randomize_size: f32::try_read_value(reader)?,
            randomize_strength: f32::try_read_value(reader)?,
            randomize_rotation: f32::try_read_value(reader)?,
            randomize_color_hue: f32::try_read_value(reader)?,
            randomize_color_saturation: f32::try_read_value(reader)?,
            randomize_color_value: f32::try_read_value(reader)?,
            noise_scale: f32::try_read_value(reader)?,
            texture_index: u32::try_read_value(reader)?,
        })
    }
}

#[derive(Debug, Clone, Copy, PartialEq)]
#[cfg_attr(feature = "serde", derive(Serialize))]
pub struct ObjectDefinitionFlags {
    pub enable_lights: bool,
}

impl From<U8Bitfield> for ObjectDefinitionFlags {
    fn from(value: U8Bitfield) -> Self {
        ObjectDefinitionFlags {
            enable_lights: value.get(0),
        }
    }
}

enum_u8! {
    pub enum StrokeDepthOrder {
        Order2DLayers = 0,
        Order3DLocation = 1,
    }
}

#[derive(Debug, Clone, PartialEq)]
#[cfg_attr(feature = "serde", derive(Serialize))]
pub struct ObjectDefinition {
    pub name: String,
    pub flags: ObjectDefinitionFlags,
    pub stroke_depth_order: StrokeDepthOrder,
}

impl Decoder<ObjectDefinition> for ObjectDefinition {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<ObjectDefinition, Error> {
        Ok(ObjectDefinition {
            name: String::try_read_value(reader)?,
            flags: U8Bitfield::try_read_value(reader)?.into(),
            stroke_depth_order: u8::try_read_value(reader)?.try_into()?,
        })
    }
}

enum_u8! {
    pub enum BlendMode {
        Regular = 0u8,
        HardLight = 1u8,
        Add = 2u8,
        Subtract = 3u8,
        Multiply = 4u8,
        Divide = 5u8,
    }
}

#[derive(Debug, Clone, Copy, PartialEq)]
#[cfg_attr(feature = "serde", derive(Serialize))]
pub struct LayerMaskFlags {
    invert: bool,
}

impl From<U8Bitfield> for LayerMaskFlags {
    fn from(value: U8Bitfield) -> Self {
        LayerMaskFlags {
            invert: value.get(0),
        }
    }
}

#[derive(Debug, Clone, PartialEq)]
#[cfg_attr(feature = "serde", derive(Serialize))]
pub struct LayerMask {
    pub layer_index: u32,
    pub flags: LayerMaskFlags,
}

impl Decoder<LayerMask> for LayerMask {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<LayerMask, Error> {
        Ok(LayerMask {
            layer_index: u32::try_read_value(reader)?,
            flags: U8Bitfield::try_read_value(reader)?.into(),
        })
    }
}

#[derive(Debug, Clone, PartialEq)]
#[cfg_attr(feature = "serde", derive(Serialize))]
pub struct LayerDefinition {
    pub name: String,
    pub object_index: u32,
    pub blend_mode: BlendMode,
    pub flags: u8,
    pub opacity: f32,
    pub translation: Vec3F32,
    pub rotation_euler: Vec3F32,
    pub scale: Vec3F32,
    pub tint_color: ColorF32,
    pub tint_factor: f32,
    pub radius_offset: f32,
    pub masks: Vec<LayerMask>,
}

impl Decoder<LayerDefinition> for LayerDefinition {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<LayerDefinition, Error> {
        Ok(LayerDefinition {
            name: String::try_read_value(reader)?,
            object_index: u32::try_read_value(reader)?,
            blend_mode: u8::try_read_value(reader)?.try_into()?,
            flags: u8::try_read_value(reader)?,
            opacity: f32::try_read_value(reader)?,
            translation: Vec3F32::try_read_value(reader)?,
            rotation_euler: Vec3F32::try_read_value(reader)?,
            scale: Vec3F32::try_read_value(reader)?,
            tint_color: ColorF32::try_read_value(reader)?,
            tint_factor: f32::try_read_value(reader)?,
            radius_offset: f32::try_read_value(reader)?,
            masks: Vec::<GreasySized<LayerMask>>::try_read_value(reader)?,
        })
    }
}

#[derive(Debug, Clone, PartialEq)]
#[cfg_attr(feature = "serde", derive(Serialize))]
pub struct BufferStrides {
    strokes: u32,
    stroke_positions: u32,
    stroke_point_attributes: u32,
    meshes: u32,
    mesh_triangle_indices: u32,
    mesh_vertex_positions: u32,
    mesh_vertex_attributes: u32,
}

impl Decoder<BufferStrides> for BufferStrides {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<BufferStrides, Error> {
        Ok(BufferStrides {
            strokes: u32::try_read_value(reader)?,
            stroke_positions: u32::try_read_value(reader)?,
            stroke_point_attributes: u32::try_read_value(reader)?,
            meshes: u32::try_read_value(reader)?,
            mesh_triangle_indices: u32::try_read_value(reader)?,
            mesh_vertex_positions: u32::try_read_value(reader)?,
            mesh_vertex_attributes: u32::try_read_value(reader)?,
        })
    }
}

#[derive(Debug, Clone, PartialEq)]
#[cfg_attr(feature = "serde", derive(Serialize))]
pub struct Frontmatter {
    pub frame_time: f32,
    pub gradients: Vec<Gradient>,
    pub textures: Vec<TextureDefinition>,
    pub mesh_materials: Vec<MeshMaterial>,
    pub stroke_materials: Vec<StrokeMaterial>,
    pub objects: Vec<ObjectDefinition>,
    pub layers: Vec<LayerDefinition>,
    pub buffer_strides: BufferStrides,
}

macro_rules! print_and_return {
    ($v:expr) => {
        {
            let result = $v;
            #[cfg(feature = "debugging")]
            {
                println!("{:?}", result);
            }
            result
        }
    };
}

impl Decoder<Frontmatter> for Frontmatter {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<Frontmatter, Error> {
        Ok(Frontmatter {
            frame_time: print_and_return!(f32::try_read_value(reader)?),
            gradients: print_and_return!(Vec::<GreasySized<Gradient>>::try_read_value(reader)?),
            textures: print_and_return!(Vec::<GreasySized<TextureDefinition>>::try_read_value(reader)?),
            mesh_materials: print_and_return!(Vec::<GreasySized<MeshMaterial>>::try_read_value(reader)?),
            stroke_materials: print_and_return!(Vec::<GreasySized<StrokeMaterial>>::try_read_value(reader)?),
            objects: print_and_return!(Vec::<GreasySized<ObjectDefinition>>::try_read_value(reader)?),
            layers: print_and_return!(Vec::<GreasySized<LayerDefinition>>::try_read_value(reader)?),
            buffer_strides: print_and_return!(GreasySized::<BufferStrides>::try_read_value(reader)?),
        })
    }
}

#[derive(Debug, Clone, PartialEq, PartialOrd)]
#[cfg_attr(feature = "serde", derive(Serialize))]
pub struct FrameLayer {
    layer_index: u32,
    stroke_count: u32,
    stroke_point_count: u32,
    mesh_count: u32,
    mesh_triangle_count: u32,
    mesh_point_count: u32,
}

impl Decoder<FrameLayer> for FrameLayer {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<FrameLayer, Error> {
        Ok(FrameLayer {
            layer_index: u32::try_read_value(reader)?,
            stroke_count: u32::try_read_value(reader)?,
            stroke_point_count: u32::try_read_value(reader)?,
            mesh_count: u32::try_read_value(reader)?,
            mesh_triangle_count: u32::try_read_value(reader)?,
            mesh_point_count: u32::try_read_value(reader)?,
        })
    }
}

#[derive(Debug, Clone, PartialEq, PartialOrd)]
pub struct FrameBuffers {
    pub strokes: OpaqueBuffer,
    pub stroke_positions: OpaqueBuffer,
    pub stroke_point_attributes: OpaqueBuffer,
    pub meshes: OpaqueBuffer,
    pub mesh_triangle_indices: OpaqueBuffer,
    pub mesh_vertex_positions: OpaqueBuffer,
    pub mesh_vertex_attributes: OpaqueBuffer,
}

impl Decoder<FrameBuffers> for FrameBuffers {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<FrameBuffers, Error> {
        Ok(FrameBuffers {
            strokes: OpaqueBuffer::try_read_value(reader)?,
            stroke_positions: OpaqueBuffer::try_read_value(reader)?,
            stroke_point_attributes: OpaqueBuffer::try_read_value(reader)?,
            meshes: OpaqueBuffer::try_read_value(reader)?,
            mesh_triangle_indices: OpaqueBuffer::try_read_value(reader)?,
            mesh_vertex_positions: OpaqueBuffer::try_read_value(reader)?,
            mesh_vertex_attributes: OpaqueBuffer::try_read_value(reader)?,
        })
    }
}

#[derive(Debug, Clone, PartialEq, PartialOrd)]
pub struct Frame {
    frame_number: u32,
    layers: Vec<FrameLayer>,
    buffers: FrameBuffers,
}

impl std::hash::Hash for Frame {
    fn hash<H: std::hash::Hasher>(&self, state: &mut H) {
        self.frame_number.hash(state);
    }
}

impl Decoder<Frame> for Frame {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<Frame, Error> {
        Ok(Frame {
            frame_number: u32::try_read_value(reader)?,
            layers: Vec::<GreasySized<FrameLayer>>::try_read_value(reader)?,
            buffers: FrameBuffers::try_read_value(reader)?,
        })
    }
}
