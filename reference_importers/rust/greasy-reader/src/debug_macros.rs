
#[macro_export]
macro_rules! debug_print_and_return {
    ($fmt: expr, $v:expr $(,$vv: expr)*) => {
        {
            let result = $v;
            #[cfg(feature = "debugging")]
            {
                println!($fmt, result, $(, $vv)*);
            }
            result
        }
    };
}

#[macro_export]
macro_rules! debug_println {
    ($v:expr $(,$vv: expr)*) => {
        {
            #[cfg(feature = "debugging")]
            {
                println!($v $(,$vv)*);
            }
        }
    };
}