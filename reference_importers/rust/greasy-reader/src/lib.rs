use std::io::Read;
use std::vec::Vec;

pub enum Error {
    Io(std::io::Error),
    MalformedHeader,
    MalformedFrontmatter,
    PodcastError(bytemuck::PodCastError),
    UnsupportedVersion { major_version: i32 },
    UnexpectedEof,
    MalformedString,
    EnumValueOutOfRange(u8)
}

macro_rules! enum_u8 {
    (pub enum $name:ident {
        $($k:ident = $v:literal,)*
    }) => (
        #[repr(u8)]
        #[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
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
pub struct GreasyHeader {
    pub major_version: i32,
}

impl ValueReader<GreasyHeader> for GreasyHeader {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<GreasyHeader, Error> {
        let mut buf = [0u8; 6];
        reader.read_exact(&mut buf)?;
        if String::from_utf8_lossy(&buf) != "GREASY" {
            return Err(Error::MalformedHeader);
        }
        let mut major_version_bytes = [0u8; 2];
        reader.read_exact(&mut major_version_bytes)?;
        let major_version: u16 = bytemuck::try_cast(major_version_bytes)?;
        if major_version > 0 {
            return Err(Error::UnsupportedVersion {
                major_version: major_version.into(),
            });
        }
        Ok(GreasyHeader {
            major_version: major_version.into(),
        })
    }
}

#[derive(Debug, Clone, PartialEq)]
pub struct Frontmatter {
    frame_time: f32,
    gradients: Vec<Gradient>,
    textures: Vec<TextureDefinition>
}

impl ValueReader<u16> for u16 {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<u16, Error> {
        let mut bytes = [0u8; 2];
        reader.read_exact(&mut bytes)?;
        Ok(bytemuck::try_cast(bytes)?)
    }
}

impl ValueReader<u32> for u32 {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<u32, Error> {
        let mut bytes = [0u8; 4];
        reader.read_exact(&mut bytes)?;
        Ok(bytemuck::try_cast(bytes)?)
    }
}

impl ValueReader<f32> for f32 {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<f32, Error> {
        let mut bytes = [0u8; 4];
        reader.read_exact(&mut bytes)?;
        Ok(bytemuck::try_cast(bytes)?)
    }
}

#[derive(Debug, Clone, Copy)]
pub struct Vec2F32 {
    pub x: f32,
    pub y: f32,
}

impl ValueReader<Vec2F32> for Vec2F32 {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<Vec2F32, Error> {
        return Ok(Vec2F32 {
            x: f32::try_read_value(reader)?,
            y: f32::try_read_value(reader)?,
        });
    }
}

#[derive(Debug, Clone, Copy)]
pub struct Vec3F32 {
    pub x: f32,
    pub y: f32,
    pub z: f32,
}

impl ValueReader<Vec3F32> for Vec3F32 {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<Vec3F32, Error> {
        return Ok(Vec3F32 {
            x: f32::try_read_value(reader)?,
            y: f32::try_read_value(reader)?,
            z: f32::try_read_value(reader)?,
        });
    }
}

pub struct Vec4F32 {
    pub x: f32,
    pub y: f32,
    pub z: f32,
    pub w: f32,
}

impl ValueReader<Vec4F32> for Vec4F32 {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<Vec4F32, Error> {
        return Ok(Vec4F32 {
            x: f32::try_read_value(reader)?,
            y: f32::try_read_value(reader)?,
            z: f32::try_read_value(reader)?,
            w: f32::try_read_value(reader)?,
        });
    }
}

#[derive(Debug, Clone)]
pub struct GreasySized<Value: ValueReader<Value>> {
    pub size: usize,
    pub value: Value,
}


impl<V: ValueReader<V>> ValueReader<GreasySized<V>> for GreasySized<V> {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<GreasySized<V>, Error> {
        let size: usize = u32::try_read_value(reader)?.try_into().unwrap();
        let mut sub_buffer = Vec::with_capacity(size);
        let read = reader.read(&mut sub_buffer)?;
        if read < size.into() {
            return Err(Error::UnexpectedEof);
        };
        let value = V::try_read_value(&mut sub_buffer.as_slice())?;
        return Ok(GreasySized { size, value });
    }
}

impl<V: ValueReader<V>> ValueReader<V> for GreasySized<V> {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<V, Error> {
        let result: GreasySized<V> = GreasySized::<V>::try_read_value(reader)?;
        Ok(result.value)
    }
}

impl<V: ValueReader<V>> ValueReader<Vec<V>> for Vec<V> {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<Vec<V>, Error> {
        let count: usize = u32::try_read_value(reader)?.try_into().unwrap();
        let mut values = Vec::with_capacity(count);
        for _ in 0..count {
            values.push(V::try_read_value(reader)?);
        }
        Ok(values)
    }
}

impl<V: ValueReader<V>> ValueReader<Vec<V>> for Vec<GreasySized<V>> {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<Vec<V>, Error> {
        let count: usize = u32::try_read_value(reader)?.try_into().unwrap();
        let mut values = Vec::with_capacity(count);
        for _ in 0..count {
            values.push(GreasySized::try_read_value(reader)?);
        }
        Ok(values)
    }
}

impl ValueReader<String> for String {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<String, Error> {
        let size: usize = u32::try_read_value(reader)?.try_into().unwrap();
        let mut buf = Vec::with_capacity(size);
        reader.read_exact(&mut buf)?;
        match String::from_utf8(buf.into()) {
            Ok(str) => Ok(str),
            Err(_) => Err(Error::MalformedString),
        }
    }
}


#[derive(Debug, Clone, PartialEq)]
pub struct Color {
    pub r: f32,
    pub g: f32,
    pub b: f32,
    pub a: f32,
}

impl ValueReader<Color> for Color {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<Color, Error> {
        return Ok(Color {
            r: f32::try_read_value(reader)?,
            g: f32::try_read_value(reader)?,
            b: f32::try_read_value(reader)?,
            a: f32::try_read_value(reader)?,
        });
    }
}

pub struct ByteColor {
    pub r: u8,
    pub g: u8,
    pub b: u8,
    pub a: u8,
}

impl ValueReader<u8> for u8 {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<u8, Error> {
        let mut buf = [0u8; 1];
        reader.read_exact(&mut buf)?;
        Ok(buf[0])
    }
}

impl ValueReader<ByteColor> for ByteColor {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<ByteColor, Error> {
        return Ok(ByteColor {
            r: u8::try_read_value(reader)?,
            g: u8::try_read_value(reader)?,
            b: u8::try_read_value(reader)?,
            a: u8::try_read_value(reader)?,
        });
    }
}

pub struct U8Bitfield(pub u8);

impl ValueReader<U8Bitfield> for U8Bitfield {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<U8Bitfield, Error> {
        return Ok(U8Bitfield(u8::try_read_value(reader)?));
    }
}

impl From<U8Bitfield> for Vec<bool> {
    fn from(value: U8Bitfield) -> Self {
        Vec::from_fn(8, |i| value.0 >> i & 0b1 == 0b1)
    }
}

impl ValueReader<Frontmatter> for Frontmatter {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<Frontmatter, Error> {
        Ok(Frontmatter {
            frame_time: f32::try_read_value(reader)?,
            gradients: Vec::<GreasySized<Gradient>>::try_read_value(reader)?,
            textures:  Vec::<GreasySized<TextureDefinition>>::try_read_value(reader)?,
        })
    }
}

pub struct OpaqueBuffer(pub Vec<u8>);

impl ValueReader<OpaqueBuffer> for OpaqueBuffer {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<OpaqueBuffer, Error> {
        let size: usize = u32::try_read_value(reader)?.try_into().unwrap();
        let mut result = Vec::with_capacity(size);
        reader.read_exact(&mut result)?;
        Ok(OpaqueBuffer(result))
    }
}

pub trait ValueReader<Value> {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<Value, Error>;
}


impl From<bytemuck::PodCastError> for Error {
    fn from(value: bytemuck::PodCastError) -> Self {
        Error::PodcastError(value)
    }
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
pub struct GradientStop {
    pub color: Color,
    pub alpha: f32,
    pub position: f32,
}

impl ValueReader<GradientStop> for GradientStop {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<GradientStop, Error> {
        Ok(GradientStop {
            color: Color::try_read_value(reader)?,
            alpha: f32::try_read_value(reader)?,
            position: f32::try_read_value(reader)?,
        })
    }
}

#[derive(Debug, Clone, PartialEq)]
pub struct Gradient {
    pub gradient_type: GradientType,
    pub color_mode: GradientColorMode,
    pub interpolation: GradientInterpolation,
    pub stops: Vec<GradientStop>,
}

impl ValueReader<Gradient> for Gradient {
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
pub struct TextureDefinition {
    pub name: String,
    pub texture_format: TextureFormat,
    pub texture_size: u32,
}

impl ValueReader<TextureDefinition> for TextureDefinition {
    fn try_read_value<R: Read>(reader: &mut R) -> Result<TextureDefinition, Error> {
        Ok(TextureDefinition {
            name: String::try_read_value(reader)?,
            texture_format: u8::try_read_value(reader)?.try_into()?,
            texture_size: u32::try_read_value(reader)?,
        })
    }
}
