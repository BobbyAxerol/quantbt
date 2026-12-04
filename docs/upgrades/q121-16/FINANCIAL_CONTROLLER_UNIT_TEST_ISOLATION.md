# Financial Unit Test Namespace Isolation

Original source regression attempt retained708PASS/one pickle FAIL. Combining
the standalone cold-schema test with a capture test importing it through the
namespace package loaded the same private module alias twice; pickle correctly
rejected the displaced class. No native/account or production pickle failure.

Keep708 exact passing nodes and their source pins. Run the failed/unexecuted
cold-schema nodes in a separate process, then each not-yet-run sibling source
module separately. No test expectations, pickle checks or production guards are
relaxed. Original900s source/1800s whole/11:02:59UTC stop/caps stay; no account,
optimizer/native/build or financial retry. New explicit unit tests are isolated
as their own module, not combined with the deliberately standalone schema file.
