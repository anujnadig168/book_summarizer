import React, { useState } from 'react';
import { coverUrl } from '../lib/format';

/** A cover, or the title in its place when there is no picture */
const Cover = ({ bookId, title, className = '', lazy = true }) => {
  const [failed, setFailed] = useState(false);
  return (
    <div className={`cover ${className} ${failed ? 'no-picture' : ''}`}>
      {failed ? <span>{title}</span> : (
        <img src={coverUrl(bookId)} alt="" loading={lazy ? 'lazy' : undefined} onError={() => setFailed(true)} />
      )}
    </div>
  );
};

export default Cover;
