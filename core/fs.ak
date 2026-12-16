# read=fs::read_to_string, write=fs::write, close=close
fn read(path str) str!
fn write(path str, parts []str)!  # concatenated
fn close(fd int)
