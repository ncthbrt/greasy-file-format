use std::{
    io::{BufReader, ErrorKind},
    vec::Vec,
};

pub enum Error {
    Io(std::io::Error),
    MalformedHeader,
    MalformedFrontmatter,
    PodcastError(bytemuck::PodCastError),
    UnsupportedVersion { major_version: i32 },
    UnexpectedEof,
    MalformedString,
}

#[derive(Debug, Clone, Copy)]
pub struct GreasyHeader {
    pub major_version: i32,
}

impl ValueReader<GreasyHeader> for GreasyHeader {
    fn try_read_value<R: std::io::Read>(reader: &mut R) -> Result<GreasyHeader, Error> {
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

#[derive(Debug, Clone, Copy)]
pub struct GreasyFrontmatter {}

impl ValueReader<u16> for u16 {
    fn try_read_value<R: std::io::Read>(reader: &mut R) -> Result<u16, Error> {
        let mut bytes = [0u8; 2];
        reader.read_exact(&mut bytes)?;
        Ok(bytemuck::try_cast(bytes)?)
    }
}

impl ValueReader<u32> for u32 {
    fn try_read_value<R: std::io::Read>(reader: &mut R) -> Result<u32, Error> {
        let mut bytes = [0u8; 4];
        reader.read_exact(&mut bytes)?;
        Ok(bytemuck::try_cast(bytes)?)
    }
}

impl ValueReader<f16> for f16 {
    fn try_read_value<R: std::io::Read>(reader: &mut R) -> Result<f16, Error> {
        let mut bytes = [0u8; 2];
        reader.read_exact(&mut bytes)?;
        Ok(bytemuck::try_cast(bytes)?)
    }
}

impl ValueReader<f32> for f32 {
    fn try_read_value<R: std::io::Read>(reader: &mut R) -> Result<f32, Error> {
        let mut bytes = [0u8; 4];
        reader.read_exact(&mut bytes)?;
        Ok(bytemuck::try_cast(bytes)?)
    }
}
#[derive(Debug, Clone, Copy)]
pub struct Vec2_F16 {
    x: f16,
    y: f16,
}

impl ValueReader<Vec2_F16> for Vec2_F16 {
    fn try_read_value<R: std::io::Read>(reader: &mut R) -> Result<Vec2_F16, Error> {
        return Ok(Vec2_F16 {
            x: f16::try_read_value(reader)?,
            y: f16::try_read_value(reader)?,
        });
    }
}
#[derive(Debug, Clone, Copy)]
pub struct Vec3_F16 {
    x: f16,
    y: f16,
    z: f16,
}

impl ValueReader<Vec3_F16> for Vec3_F16 {
    fn try_read_value<R: std::io::Read>(reader: &mut R) -> Result<Vec3_F16, Error> {
        return Ok(Vec3_F16 {
            x: f16::try_read_value(reader)?,
            y: f16::try_read_value(reader)?,
            z: f16::try_read_value(reader)?,
        });
    }
}
#[derive(Debug, Clone, Copy)]
pub struct Vec4_F16 {
    x: f16,
    y: f16,
    z: f16,
    w: f16,
}

impl ValueReader<Vec4_F16> for Vec4_F16 {
    fn try_read_value<R: std::io::Read>(reader: &mut R) -> Result<Vec4_F16, Error> {
        return Ok(Vec4_F16 {
            x: f16::try_read_value(reader)?,
            y: f16::try_read_value(reader)?,
            z: f16::try_read_value(reader)?,
            w: f16::try_read_value(reader)?,
        });
    }
}
#[derive(Debug, Clone, Copy)]
pub struct Vec2_F32 {
    x: f32,
    y: f32,
}

impl ValueReader<Vec2_F32> for Vec2_F32 {
    fn try_read_value<R: std::io::Read>(reader: &mut R) -> Result<Vec2_F32, Error> {
        return Ok(Vec2_F32 {
            x: f32::try_read_value(reader)?,
            y: f32::try_read_value(reader)?,
        });
    }
}

#[derive(Debug, Clone, Copy)]
pub struct Vec3_F32 {
    x: f32,
    y: f32,
    z: f32,
}

impl ValueReader<Vec3_F32> for Vec3_F32 {
    fn try_read_value<R: std::io::Read>(reader: &mut R) -> Result<Vec3_F32, Error> {
        return Ok(Vec3_F32 {
            x: f32::try_read_value(reader)?,
            y: f32::try_read_value(reader)?,
            z: f32::try_read_value(reader)?,
        });
    }
}

pub struct Vec4_F32 {
    x: f32,
    y: f32,
    z: f32,
    w: f32,
}

impl ValueReader<Vec4_F32> for Vec4_F32 {
    fn try_read_value<R: std::io::Read>(reader: &mut R) -> Result<Vec4_F32, Error> {
        return Ok(Vec4_F32 {
            x: f32::try_read_value(reader)?,
            y: f32::try_read_value(reader)?,
            z: f32::try_read_value(reader)?,
            w: f32::try_read_value(reader)?,
        });
    }
}

#[derive(Debug, Clone)]
pub struct GreasySized<Value: Debug + Clone> {
    pub size: u32,
    pub value: Value,
}

impl<T> From<GreasySized<T>> for T {
    fn from(value: GreasySized<T>) -> Self {
        value.value
    }
}

impl<V: Debug + Clone + ValueReader<V>> ValueReader<GreasySized<V>> for GreasySized<V> {
    fn try_read_value<R: std::io::Read>(reader: &mut R) -> Result<GreasySized<V>, Error> {
        let size = u32::try_read_value(reader)?;
        let mut sub_buffer = [0u8; size];
        let read = reader.read(&mut sub_buffer)?;
        if read < size.into() {
            return Err(Error::UnexpectedEof);
        };
        let value = V::try_read_value(&mut sub_buffer)?;
        return Ok(GreasySized { size, value });
    }
}

impl<V: ValueReader<V>> ValueReader<Vec<V>> for Vec<V> {
    fn try_read_value<R: std::io::Read>(reader: &mut R) -> Result<Vec<V>, Error> {
        let count: usize = u32::try_read_value(reader)?.into();
        let values = Vec::with_capacity(count);
        for i in 0..count {
            values.push(V::try_read_value(reader)?);
        }
        Ok(values)
    }
}

impl ValueReader<string> for String {
    fn try_read_value<R: std::io::Read>(reader: &mut R) -> Result<String, Error> {
        let size: usize = u32::try_read_value(reader)?.into();
        let mut buf = [0u8; size];
        reader.read_exact(&mut buf)?;
        match String::from_utf8(buf.into()) {
            Ok(str) => Ok(str),
            Err(err) => Err(Error::MalformedString),
        }
    }
}

pub struct Color {
    pub r: f32,
    pub g: f32,
    pub b: f32,
    pub a: f32,
}

impl ValueReader<Color> for Color {
    fn try_read_value<R: std::io::Read>(reader: &mut R) -> Result<Color, Error> {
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

impl ValueReader<ByteColor> for ByteColor {
    fn try_read_value<R: std::io::Read>(reader: &mut R) -> Result<ByteColor, Error> {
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
    fn try_read_value<R: std::io::Read>(reader: &mut R) -> Result<U8Bitfield, Error> {
        return Ok(U8Bitfield(u8::try_read_value(reader)));
    }
}

impl From<U8Bitfield> for Vec<bool> {
    fn from(value: U8Bitfield) -> Self {
        Vec::from_fn(8, |i| value.0 >> i & 0b1 == 0b1)
    }
}

impl ValueReader<GreasyFrontmatter> for GreasyFrontmatter {
    fn try_read_value<R: std::io::Read>(reader: &mut R) -> Result<GreasyFrontmatter, Error> {
        Ok(GreasyFrontmatter {})
    }
}

pub struct OpaqueBuffer(pub Vec<u8>);

impl ValueReader<OpaqueBuffer> for OpaqueBuffer {
    fn try_read_value<R: std::io::Read>(reader: &mut R) -> Result<OpaqueBuffer, Error> {
        let size: usize = u32::try_read_value(reader)?.into();
        let mut result = Vec::with_capacity(size);
        reader.read_exact(&mut result);
        Ok(OpaqueBuffer(result))
    }
}

pub(crate) trait ValueReader<Value> {
    fn try_read_value<R: std::io::Read>(reader: &mut R) -> Result<Value, Error>;
}

pub struct GreasyReader<Reader: std::io::Read> {
    reader: Reader,
    read_header: bool,
    frontmatter: Option<GreasyFrontmatter>,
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

impl<R: std::io::Read> GreasyReader<R> {
    pub fn new(reader: R) -> GreasyReader<R> {
        Self {
            reader,
            read_header: false,
            frontmatter: None,
        }
    }

    pub fn read_frontmatter<'a>(&'a mut self) -> Result<GreasyFrontmatter, Error> {
        Err(Error::MalformedFrontmatter)
    }

    pub fn read_header<'a>(&'a mut self) -> Result<GreasyHeader, Error> {}
}
