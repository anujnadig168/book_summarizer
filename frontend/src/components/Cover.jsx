import React, { useState } from 'react';
import { coverUrl } from '../lib/format';

const Cover = ({ bookId, title }) => {
  const [failed, setFailed] = useState(false);
  return (
    <div className="cover">
      {failed ? <span>{title}</span> : (
        <img src={coverUrl(bookId)} alt="" loading="lazy" onError={() => setFailed(true)} />
      )}
    </div>
  );
};

export default Cover;
