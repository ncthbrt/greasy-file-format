use std::fs::File;
use std::io::Read;
use clap::Parser;
use clio::*;
use greasy_reader::{GreasyFile, GreasyFileContents};
use greasy_reader::GreasyFileContents::Eof;

#[derive(Parser, Debug)]
#[command(version, about, long_about = None)]
struct Args {
    /// Name of the person to greet
    #[clap(long, short, value_parser = clap::value_parser!(ClioPath).exists().is_file())]
    file_path: ClioPath,
    #[clap(long, short)]
    print_frames: Option<bool>
}

fn main() -> std::result::Result<(), greasy_reader::decoders::Error> {
    let args = Args::parse();
    let path_arg = args.file_path.canonicalize().unwrap();
    let reader = std::fs::File::open(path_arg)?;
    let mut greasy_file = GreasyFile::new(reader)?;
    let frontmatter = &greasy_file.frontmatter;
    let frontmatter_str = yaml_serde::to_string(frontmatter).unwrap();
    println!("Frontmatter\n---");
    println!("{}\n---", frontmatter_str);
    if args.print_frames.unwrap_or(false) {
        while true {
            let contents = greasy_file.try_next()?;
            if matches!(contents, Eof) {
                break;
            };
            match contents {
                GreasyFileContents::Texture(_) => {}
                GreasyFileContents::Frame(frame) => {
                    println!("Frame\n---");
                    println!("frame_number: {}", frame.frame_number);
                    let value_str = yaml_serde::to_string(&frame.layers).unwrap();
                    println!("{}\n---", value_str);
                }
                Eof => {}
            };

        }
    }
    Ok(())
}