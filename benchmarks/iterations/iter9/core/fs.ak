# read=fs::read_to_string, write=fs::write, close=close
fn read(path str) str!  # whole file
fn write(path str, parts []str)!  # create/truncate, write the parts in order
fn close(fd int)  # close descriptor
