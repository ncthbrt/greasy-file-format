#[derive(Debug, Clone, Copy)]
pub struct GreasyHeader {
    pub major_version: i32,
}

#[derive(Debug, Clone, Copy)]
pub struct GreasyFrontmatter {}

pub struct GreasyReader<Reader: std::io::Read> {
    reader: Reader,
    read_header: bool,
    frontmatter: Option<GreasyFrontmatter>,
}

pub enum Error {
    Io(std::io::Error),
    MalformedHeader,
    MalformedFrontmatter,
    PodcastError(bytemuck::PodCastError),
    UnsupportedVersion { major_version: i32 },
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

    pub fn read_header<'a>(&'a mut self) -> Result<GreasyHeader, Error> {
        let mut buf = [0u8; 6];
        self.reader.read_exact(&mut buf)?;
        if String::from_utf8_lossy(&buf) != "GREASY" {
            return Err(Error::MalformedHeader);
        }
        let mut major_version_bytes = [0u8; 2];
        self.reader.read_exact(&mut major_version_bytes)?;
        let major_version: u16 = bytemuck::try_cast(major_version_bytes)?;
        if major_version > 0 {
            return Err(Error::UnsupportedVersion {
                major_version: major_version.into(),
            });
        }
        self.read_header = true;
        Ok(GreasyHeader {
            major_version: major_version.into(),
        })
    }
}
