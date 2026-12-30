// Five segments showing which Leitner box a bug is in.
export default function BoxMeter({ box }) {
  return (
    <span className={`meter ${box === 5 ? "mastered" : ""}`} role="img" aria-label={`Box ${box} of 5`}>
      {[1, 2, 3, 4, 5].map((n) => <i key={n} className={n <= box ? "on" : ""} />)}
      <span>Box {box}</span>
    </span>
  );
}
