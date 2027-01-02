use crate::decoders::{Decoder, Error, Frame, Frontmatter, GreasySized, Header, TextureFormat};
use flate2::read::GzDecoder;
use std::io::{Cursor, Read};
use serde::Serialize;

pub mod decoders;
pub(crate) mod debug_macros;

#[derive(Debug, PartialEq, PartialOrd, Eq, Ord)]
enum CurrentSection {
    Textures,
    Frames,
}

pub struct GreasyFile<R: Read> {
    pub major_version: u32,
    pub frontmatter: Frontmatter,
    reader: GzDecoder<R>,
    remaining_texture_bytes: usize,
    remaining_items: usize,
    texture_index: usize,
    current_section: CurrentSection,
}

#[derive(Debug, Clone, PartialEq)]
#[cfg_attr(feature = "serde", derive(Serialize))]
pub struct TextureFile<R: Read> {
    pub name: String,
    pub texture_format: TextureFormat,
    pub texture_index: usize,
    pub texture_size: usize,
    pub reader: R,
}


#[derive(Debug, Clone, PartialEq)]
#[cfg_attr(feature = "serde", derive(Serialize))]
pub enum GreasyFileContents<TextureReader: Read> {
    Texture(TextureFile<TextureReader>),
    Frame(Frame),
    Eof,
}

impl<R: Read> GreasyFile<R> {
    pub fn new(reader: R) -> Result<GreasyFile<R>, Error> {
        let mut reader = GzDecoder::new(reader);
        let major_version= Header::try_read_value(&mut reader)?.major_version;
        let frontmatter: Frontmatter = GreasySized::<Frontmatter>::try_read_value(&mut reader)?;
        let remaining_textures = frontmatter.textures.len();
        let file = GreasyFile {
            major_version,
            frontmatter,
            remaining_texture_bytes: u32::try_read_value(&mut reader)? as usize,
            remaining_items: remaining_textures,
            reader,
            texture_index: 0,
            current_section: CurrentSection::Textures,
        };
        Ok(file)
    }

    pub fn try_next(&mut self) -> Result<GreasyFileContents<impl Read>, Error> {
        if self.current_section == CurrentSection::Textures && self.remaining_items == 0 {
            if self.remaining_texture_bytes > 0 {
                return Err(Error::LargerThanExpectedTextureBufferSize);
            }
            self.current_section = CurrentSection::Frames;
            self.remaining_items = u32::try_read_value(&mut self.reader)? as usize;
        };
        match self.current_section {
            CurrentSection::Textures => {
                let texture_definition = self.frontmatter.textures.get(self.texture_index).unwrap();
                let texture_size = texture_definition.texture_size;
                let texture_format = texture_definition.texture_format;
                let mut data = Vec::with_capacity(texture_size);
                let texture_index = self.texture_index;
                self.reader.read_exact(&mut data)?;
                self.remaining_items -= 1;
                self.remaining_texture_bytes -= texture_size;
                self.texture_index += 1;
                Ok(GreasyFileContents::Texture(TextureFile {
                    name: texture_definition.name.clone(),
                    texture_format,
                    texture_size,
                    texture_index,
                    reader: Cursor::new(data),
                }))
            }
            CurrentSection::Frames if (self.remaining_items > 0) => {
                self.remaining_items -= 1;
                Ok(GreasyFileContents::Frame(
                    GreasySized::<Frame>::try_read_value(&mut self.reader)?,
                ))
            }
            _ => Ok(GreasyFileContents::Eof),
        }
    }
}
