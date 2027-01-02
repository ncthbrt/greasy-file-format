use clap::Parser;
use clio::*;
use greasy_reader::GreasyFile;
#[derive(Parser, Debug)]
#[command(version, about, long_about = None)]
struct Args {
    /// Name of the person to greet
    #[clap(long, short, value_parser = clap::value_parser!(ClioPath).exists().is_file())]
    file_path: ClioPath
}

fn main() -> std::result::Result<(), greasy_reader::decoders::Error> {
    let args = Args::parse();
    let path_arg = args.file_path.canonicalize().unwrap();
    let reader = std::fs::File::open(path_arg)?;
    let greasy_file = GreasyFile::new(reader)?;
    let frontmatter = greasy_file.frontmatter;
    let frontmatter_str = yaml_serde::to_string(&frontmatter).unwrap();
    println!("Frontmatter\n---");
    println!("{}", frontmatter_str);
    Ok(())
}